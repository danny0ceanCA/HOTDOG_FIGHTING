"""Statewide features for the Regional editions."""

from flask import url_for


STATE_FEATURES = {
    'california-mma-has-more-than-one-fight-town': {
        'title': 'California MMA Has More Than One Fight Town',
        'type': 'Feature',
        'state': 'ca',
        'sport': 'mma',
        'published_at': '2026-12-23T16:57:30+00:00',
        'published_on': '2026-12-23',
        'summary': "John Parreira still goes home to Turlock for rounds. Brendan Farnsworth went from the Central Coast to a title fight in Burbank. In January, two Paso Robles lightweights will give Visalia a reason to get there early.",
        'body': """Carlos Becerra was getting rounds in with John Parreira over Thanksgiving at Alpha Fit in Turlock. Becerra started working with him when he was seven. Parreira is coached by Combat U at Sacramento State now, but there was still a place in his preparation for the gym where he learned to fight. A few weeks later, Becerra watched him headline at Sacramento State.

“I call us the nobodies that prepare for anybody.”

Daniel Stonefield made Parreira work in the first round at Battle at the Hive 5. Stonefield got into the clinch and slowed down a fighter who likes to get going early. In the second, Parreira backed him to the fence and stopped him 45 seconds into the round. CAMO lists Parreira at 3–0. When he got the microphone afterward, he called out Andrew Beatty.

Becerra had told Parreira’s family years earlier that he expected John to reach a moment like this. He couldn’t have known which building it would happen in or who would be standing across from him.

“I didn’t know exactly the scenarios and the circumstances that were going to surround it. And I’m pleasantly surprised by all that, but the reality is I’m not surprised by the outcome. I’m not surprised by the moment.”

I want to see if the Beatty fight comes together. I’m also curious what Parreira’s next opponent takes from the Stonefield fight. The first round showed that somebody can make him spend time doing work he didn’t come in expecting to do. The second showed how quickly he can get back to the kind of fight he wants. At 3–0, that’s more interesting to me than how fast he can get to 4–0.

## The long way to the last walkout

A week later, at the Burbank Marriott, Brendan Farnsworth walked out last at UNF 37. He made his amateur MMA debut with UpNext Fighting in April 2024 and had fought for the promotion ever since. By December he was taking a fight above his usual weight for a California state title.

“I fight out of LA, I live in LA, but I grew up in the Central Coast.”

Farnsworth started in jiu-jitsu and had just earned his brown belt when he spoke with Hotdog Fighting. He’d already had a fight force him to reconsider what he could count on in the cage. That was against Weston Quiroz, in his fourth amateur bout.

“It was a good fight, man. It was one of those fights where I really relied on my grappling and he just had better hands than me at the time. It was a good lesson for me.”

Farnsworth usually fights at lightweight. He moved up to 170 to face Diego Sanchez, whom he’d trained with once and considered one of the most well-rounded fighters he’d faced. Sanchez stopped him two seconds before the first-round horn. He left Burbank with the California amateur welterweight title and an 8–1 record.

I’d like to hear Sanchez talk about what he wants from the belt. A first defense could give another California welterweight the same chance he took in Burbank. For Farnsworth, the next fight will tell us whether he wants more time at 170 or sees his future back at 155. He was willing to talk about what he learned from the Quiroz fight. I’d be interested to hear what he took from this one, too.

## The part of the record you can’t look up

Earlier on the Burbank card, Rafayel Ktikyan won a unanimous decision over Colin Lauterbach. Ktikyan moved from Armenia at 18. He told us he’d also fought in Abu Dhabi and Spain, and that he’d sometimes competed several times in a day overseas. Lauterbach was his sixth fight in the United States. Ktikyan had been doing this for longer than that number suggested.

He also knew what people who’d watched him here were likely to remember.

“In my fights, usually people see more wrestling stuff, but in the gym, I do more striking too.”

When we asked if there was a fighter whose style he wanted to follow, he put it another way.

“I’m trying to take something from every fighter, you know? It’s not like I want to be like him, no.”

Ktikyan told us he and his team were working toward a pro debut. Whoever gets that first assignment, I’ll be watching for the part of his game he says we haven’t seen much of. I have an almost opposite question about Nurlan Kismetollayev, who knocked out Brayan Ramirez in 84 seconds on the same card. He’s 3–0 with three first-round finishes. What does the fight look like when somebody makes it back to the stool across from him?

## Get to Visalia early

The next card I’d circle is 559 Fights 130 on Jan. 8. Ibrahim Peters and Trevon Bridewell are both Paso Robles lightweights. They won on the same card in August and are back on the same bill in Visalia, with Peters booked against Gemini Lopez and Bridewell against Brock Cunnings. There’s a heavyweight club title fight on the card, too, but those are the two bouts I’d get there early for.

Later in January, there are FXC shows in Wheatland and Pleasanton, an A1 Combat prospect card in Sacramento, and another UNF show in Commerce. You could spend the month following champions. I’d spend some of it looking a few bouts down the card. Farnsworth remembered what it felt like to be one of the names on an amateur bill. A couple of years later he was making the last walk in Burbank. Somebody on that Visalia card is still at the part where you can see them coming.""",
    },
}


def state_feature_stories():
    return [
        dict(article, event_slug='', story_slug=slug, kind=article['type'], interview=False,
             path=url_for('regional_feature', slug=slug))
        for slug, article in STATE_FEATURES.items()
    ]
