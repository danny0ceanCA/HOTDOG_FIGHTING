from unittest import TestCase

from boxing_guide import boxing_evidence


class BoxingEvidenceTests(TestCase):
    slug = 'boxing-930538'
    card = dict(category='boxing', name='January Boxing Event', state='ca', date='2027-01-23',
                venue='San Jose, CA',
                url='https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930538')

    def page(self, when='Saturday, January 23, 2027 (12:00 PM - 6:00 PM)', description=''):
        fields = {'Date/Time': when, 'Host': 'ArmorUp Boxing Club', 'Sanction #': '27-01-930538',
                  'Site/Location': 'ArmorUp Boxing Club<br>398 N Capitol Ave<br>San Jose, CA&nbsp; 95133'}
        rows = ''.join(f'<div class="row"><div class="wp-blue fw-bold">{key}</div><div>{value}</div></div>'
                       for key, value in fields.items())
        return (f'<title>January Boxing Event</title>{rows}'
                '<div><div><h4>Sanctioned Event Description</h4></div></div>'
                f'<div class="pb-4">{description}</div>'
                '<div>Contact Coach Test at 555-555-0100</div>')

    def test_venue_and_description_sessions_exclude_contacts_and_registration(self):
        html = self.page(description='<p>Weigh ins 9am-11am Physicals 11am-12pm Doors open 12pm First bout 1pm</p>'
                                     '<p>Registration $40</p><p>General admission $15</p>'
                                     '<p>Email Person Name at private@example.org</p>')
        evidence = boxing_evidence(self.slug, self.card, html)
        self.assertEqual(evidence['venue'], 'ArmorUp Boxing Club, 398 N Capitol Ave, San Jose, CA 95133')
        facts = ' '.join(evidence['facts'])
        for detail in ('Doors open at 12pm', 'First bout at 1pm', 'General admission $15', 'January 23, 2027'):
            self.assertIn(detail, facts)
        for private in ('Coach Test', '555', 'Person Name', '@', '$40', '11am'):
            self.assertNotIn(private, facts)

    def test_multiday_sessions_retain_conditions_and_are_scoped_to_the_right_day(self):
        card = dict(self.card, end_date='2027-01-24')
        html = self.page('1/23/2027 - 1/24/2027',
                         '<p>Saturday, January 23 – IF NEEDED</p><ul><li>Bouts begin: 7:00 PM</li></ul>'
                         '<p>Sunday, January 24</p><ul><li>Doors open: 11:00 AM</li></ul>'
                         '<p>Monday, January 25</p><ul><li>First bell: 10:00 AM</li></ul>')
        evidence = boxing_evidence(self.slug, card, html)
        self.assertIn('Saturday, January 23 – IF NEEDED — bouts begin at 7:00 PM.', evidence['facts'])
        self.assertIn('Sunday, January 24 — doors open at 11:00 AM.', evidence['facts'])
        self.assertNotIn('Monday', str(evidence))
        self.assertIsNone(boxing_evidence(self.slug, self.card, html))
        series = self.page('1/23/2027 - 1/24/2027',
                           '<p>January 23rd - First Gym</p><p>January 24th - Another Arena</p>')
        self.assertIsNone(boxing_evidence(self.slug, card, series))

    def test_reject_unverified_event_or_venue(self):
        html = self.page()
        for wrong in [dict(self.card, url='https://example.org'), dict(self.card, date='2027-02-13'),
                      dict(self.card, venue='Oakland, CA'), dict(self.card, state='nj')]:
            self.assertIsNone(boxing_evidence(self.slug, wrong, html))
        for bad_source in [html.replace('930538', '930537'), html.replace('January Boxing', 'May Boxing'),
                           html.replace('398 N Capitol Ave<br>', ''), html.replace('ArmorUp Boxing Club', 'TBD'),
                           html.replace('398 N Capitol Ave', '555-555-0100'), html + '<h1>Cancelled</h1>',
                           html + html]:
            self.assertIsNone(boxing_evidence(self.slug, self.card, bad_source))
