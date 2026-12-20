"""Optical reader for the Louisiana commission's flattened MMA report.

Run the native renderer and recognizer in a bounded child process. Only the
event identity and public result cells cross back into the editorial worker.
"""
import json
from pathlib import Path
import re
import subprocess
import sys


def scan_document(content):
    try:
        result = subprocess.run(
            [sys.executable, '-I', str(Path(__file__).resolve())], input=content,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=25,
            env={'OMP_THREAD_LIMIT': '1', 'LANG': 'C.UTF-8'},
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        # Keep a previously verified report when the reader itself is unavailable.
        raise OSError('Louisiana optical reader unavailable') from exc
    return json.loads(result.stdout)


# Boxes use a 1188 x 918 reference grid, scaled to each rendering. Page one
# has the event header followed by four rows. Continuation pages hold eight.
ROW_HEIGHT = 95.2
DIGITS = '0123456789'
NUMBER = (39.7, 36.4, 68.5, 52.1)
FIRST = (195, 16, 318, 32)
SECOND = (195, 63.5, 318, 79.5)
METHOD = (667.5, 6, 848.5, 22)
ROUND = (586.4, 36.3, 614.9, 52)
TIME = (627, 36.5, 655.7, 52.1)


class Form:
    def __init__(self, image, api):
        self.image = image
        self.scale = image.width / 1188
        self.api = api

    def crop(self, box, top=0):
        x, y, right, bottom = box
        return self.image.crop(tuple(round(v * self.scale) for v in (x, top + y, right, top + bottom)))

    def text(self, box, top=0, *, digits=False, confidence=75):
        from PIL import ImageOps

        cell = ImageOps.expand(self.crop(box, top), 10, fill=255)
        self.api.SetVariable('tessedit_char_whitelist', DIGITS if digits else '')
        self.api.SetImageBytes(cell.tobytes(), cell.width, cell.height, 1, cell.width)
        value = ' '.join(self.api.GetUTF8Text().split())
        if not value or self.api.MeanTextConf() < confidence:
            raise ValueError('Unreadable result field')
        return value

    def header(self):
        if self.text((29, 25, 507, 57)) != 'MIXED MARTIAL ARTS BOUT RESULTS':
            raise ValueError('Unknown report')
        if self.text((667.4, 96, 909, 113)) != 'Louisiana':
            raise ValueError('Wrong jurisdiction')
        month, day, year = [self.text(box, digits=True) for box in
                            ((1009, 73, 1027, 89), (1036, 73, 1055, 89), (1064.6, 73, 1102.2, 89))]
        return dict(date=f'{year}-{month}-{day}', event=self.text((668, 120, 909, 136)),
                    city=self.text((667.4, 73, 909, 89)))

    def selected(self, top, center):
        # A selected radio button has a black central dot. A blank control
        # has a white center. Reject faint or misaligned marks.
        def ink(radius):
            region = self.crop((544 - radius, center - radius, 544 + radius, center + radius), top)
            return sum(255 - shade for shade in region.tobytes()) / (255 * self.scale**2)

        # Both controls must have the printed outer ring, even the empty one.
        if not 15 < ink(8) - ink(4) < 60:
            raise ValueError('Missing winner control')
        dot = self.crop((542, center - 1.7, 546, center + 1.7), top)
        shade = sum(dot.tobytes()) / (dot.width * dot.height)
        if 40 < shade < 225:
            raise ValueError('Unclear winner mark')
        return shade <= 40

    def row(self, top):
        marks = [self.selected(top, center) for center in (27.4, 60)]
        if all(self.crop(box, top).getextrema()[0] > 160 for box in (NUMBER, FIRST, SECOND, METHOD, ROUND, TIME)):
            if any(marks):
                raise ValueError('Orphan winner mark')
            return None
        number = int(self.text(NUMBER, top, digits=True))
        sport = self.text((124, 79, 186, 93.8), top, confidence=60).lower().removesuffix('-title')
        if sport in ('muay thai', 'mt', 'k1', 'kickboxing', 'bare knuckle'):
            return dict(number=number, sport=sport)
        if sport not in ('mma', 'boxing'):
            raise ValueError('Unknown discipline')
        method = self.text(METHOD, top)
        if re.fullmatch(r'TKO(?:\s*[-+«•]\s*(?:Ref\w*|Doctor|Arm)\b.*)?', method, re.I):
            method = 'TKO'
        elif re.fullmatch(r'knock ?out|KO', method, re.I):
            method = 'KO'
        elif re.fullmatch(r'(?:Tech(?:nical)? )?Submission(?:\s*(?:-|by )\s*[\w &’\'-]+)?', method, re.I):
            method = 'Technical submission' if method.lower().startswith('tech') else 'Submission'
        elif re.fullmatch(r'DQ - Illegal Knee|Disqualification(?: \(mouthpiece\))?', method, re.I):
            method = 'Disqualification'
        elif re.fullmatch(r'(?:Unanimous |Split |Majority )?(?:Decision )?Draw', method, re.I):
            method = 'Draw'
        elif re.fullmatch(r'(?:Unanimous|Split|Majority) Decision', method, re.I):
            method = method.capitalize()
        else:
            raise ValueError('Unrecognized method')
        if sum(marks) != (0 if method == 'Draw' else 1):
            raise ValueError('Winner marks disagree with result')
        names = [self.text(box, top) for box in (FIRST, SECOND)]
        if not all(name[0].isupper() for name in names):
            raise ValueError('Unclear fighter name')
        clock = self.text(TIME, top)
        winner = int(marks[1])
        return dict(number=number, sport=sport, winner=names[winner], loser=names[1-winner],
                    scheduled=int(self.text((86.6, 36.4, 115.2, 52.1), top, digits=True)),
                    round=int(self.text(ROUND, top, digits=True)), time='End' if clock.lower() == 'end' else clock,
                    method=method)

    def page(self, first):
        top = 428.2 if first else 47.7
        for left, right, label in ((191, 322, 'FIGHTER NAME'), (514, 579, 'WINNER'), (663, 852, 'METHOD')):
            if self.text((left, -19, right, -1.4), top) != label:
                raise ValueError('Unrecognized column layout')
        rows = [self.row(top + i * ROW_HEIGHT) for i in range(4 if first else 8)]
        return dict(header=self.header() if first else None, rows=rows)


def recognize(content):
    import pypdfium2 as pdfium
    import tessdata
    from tesserocr import PSM, PyTessBaseAPI

    try:
        with pdfium.PdfDocument(content) as doc, PyTessBaseAPI(
                path=tessdata.data_path(), lang='eng', psm=PSM.SINGLE_LINE) as api:
            if not 1 <= len(doc) <= 5:
                return None
            rows = []
            for index, page in enumerate(doc):
                if tuple(round(x) for x in page.get_size()) != (792, 612):
                    return None
                reads = []
                for scale in (4.5, 3.75):
                    bitmap = page.render(scale=scale, grayscale=True)
                    reads.append(Form(bitmap.to_pil(), api).page(index == 0))
                    bitmap.close()
                page.close()
                if reads[0] != reads[1] and json.dumps(reads[0]).casefold() != json.dumps(reads[1]).casefold():
                    return None
                if not index:
                    header = reads[0]['header']
                if not reads[0]['rows'][0]:
                    return None
                rows.extend(reads[0]['rows'])
            while rows and not rows[-1]:
                rows.pop()
            if not rows or any(not row or row['number'] != n for n, row in enumerate(rows, 1)):
                return None
            return dict(**header, bouts=rows)
    except (ValueError, pdfium.PdfiumError):
        return None


if __name__ == '__main__':
    if sys.platform == 'linux':
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (18, 20))
        resource.setrlimit(resource.RLIMIT_AS, (320 * 1024**2,) * 2)
    print(json.dumps(recognize(sys.stdin.buffer.read(4 * 1024**2 + 1))))
