"""Statewide features for the Regional editions."""

from flask import url_for


STATE_FEATURES = {
    'jayce-murphy-back-in-bangor': {
        'title': 'Jayce Murphy Needed a Second Round in Bangor. He Left With the Belt.',
        'type': 'Feature',
        'state': 'me',
        'sport': 'mma',
        'published_at': '2026-12-24T18:22:05+00:00',
        'published_on': '2026-12-24',
        'staff_pen_name': 'Jorge Ramos',
        'summary': 'The first two men Jayce Murphy beat in the New England Fights cage were out of there in a round. Eric Checinski made him come back for the second. Murphy took the belt home to Bucksport.',
        'body': """The first two men Jayce Murphy beat in the New England Fights cage were out of there in a round. Eric Checinski made him come back for the second. Murphy took the belt home to Bucksport.

I’d love to see a picture of the two of them side by side at weigh-ins. Murphy stands 6 feet 3 inches tall and fights at bantamweight. Try to find a guy that long at 135 to help you get ready for a title defense. Now tell him to spend a whole round trying to take your arm home.

Checinski already had a pretty good trip to Maine under his belt. The American Top Team fighter came up from Florida in June and beat Ezra Butler on all three cards at NEF 67. His first fight outside Florida had made him a champion. His first defense brought him back to Bangor on Nov. 14.

Murphy had made his amateur debut there in May 2025. A year and a half later, he caught Checinski in a second-round armbar at the Cross Insurance Center. That made three submissions in three NEF wins. It also gave Young’s MMA a new amateur champion at 135.

What do you ask for if you’re the next guy in line? Give me the round Checinski got through. Everybody’s going to want to see the armbar. The fighter who has to deal with those long legs next might get more out of watching how Checinski made it to his corner the first time.""",
        'sources': [
            ('NEF title announcement', 'https://nefights.com/135-title-on-the-line-at-69/'),
            ('WABI results from Bangor', 'https://www.wabi.tv/2026/11/20/local-mma-fighters-win-championships-nef-69-crossfire/?outputType=amp'),
        ],
    },
    'stamford-new-haven-one-round-apart': {
        'title': 'Stamford and New Haven Were One Round Apart at Mohegan Sun',
        'type': 'Feature',
        'state': 'ct',
        'sport': 'boxing',
        'published_at': '2026-12-24T18:22:05+00:00',
        'published_on': '2026-12-24',
        'staff_pen_name': 'Tim Smith',
        'summary': 'Change one round on all three scorecards and Douglas Marroquin and Daine Smikle could have walked out of Mohegan Sun with the same thing they’d walked in with. Two unbeaten records.',
        'body': """Change one round on all three scorecards and Douglas Marroquin and Daine Smikle could have walked out of Mohegan Sun with the same thing they’d walked in with. Two unbeaten records.

All three judges gave Stamford’s Marroquin a 58–56 decision over New Haven’s Smikle in July. Take a 10–9 round from Marroquin and give it to Smikle. Now you’ve got 57–57 across the board. That’s how close the two Connecticut middleweights came to going home with a draw.

If I could bring back one Connecticut undercard fight from this year, this would be it. Smikle had the length to make Marroquin work just to get close. Marroquin did his best work in combinations once he got there, and his late push won him the fight. He came out 11–0. Smikle went home 4–1.

Here’s my argument for giving them eight rounds next time. The first six told us Marroquin could get inside often enough to win a close one. I want to see what Smikle does when he still has two rounds to answer that late run. Can he meet Marroquin with the jab, step off and make him start over? Or has Marroquin already figured out how to get past it by then?

Stamford has the win. New Haven has a pretty good reason to want another crack. Put the two gyms in the same room again and I’ll take a seat close enough to hear both corners between rounds.""",
        'sources': [
            ('Championship Jackpot results', 'https://fightnews.com/full-report-championship-jackpot-2026/192962'),
            ('Smikle on the loss', 'https://fightnews.com/both-feet-in-daine-smikle-looks-to-rebound-november-7-at-encore-boston-harbor/198909'),
        ],
    },
    'kendrick-ball-twelve-nights-in-lincoln': {
        'title': 'Worcester Gets Kendrick Ball Jr. in January. Lincoln Saw Him First.',
        'type': 'Feature',
        'state': 'ri',
        'sport': 'boxing',
        'published_at': '2026-12-24T18:22:05+00:00',
        'published_on': '2026-12-24',
        'staff_pen_name': 'Mike Thompson',
        'summary': 'By the time Kendrick Ball Jr. got back to Lincoln in September, eight years had gone by since he’d last fought there. Job Herrera got less than two rounds with him.',
        'body': """By the time Kendrick Ball Jr. got back to Lincoln in September, eight years had gone by since he’d last fought there. Job Herrera got less than two rounds with him.

Ball stopped Herrera in the second on Sept. 26 at Bally’s Lincoln. It was Ball’s 12th fight in the building where he turned pro in 2016. Add the Herrera result to the record CES kept for his first 11 visits and you get 11 wins, a draw and eight stoppages in one Rhode Island venue.

That draw is the number I keep coming back to. Somewhere in that room there might have been a fan who bought a ticket the night Ball had to settle for a draw, saw him win the next time out and then brought somebody along to see the kid from Worcester. Twelve appearances give a crowd time to develop an opinion on a fighter. Eight years away gives them a pretty good reason to come see what changed.

On Jan. 22, Ball gets the main event at the DCU Center in Worcester. It’ll be his hometown’s turn to make the noise. Lincoln has a pretty convincing claim on the first chapter.

If you were there for his pro debut, what do you remember about that night? We’d love to hear from the people who saw him before anybody had a dozen trips to Lincoln to count.""",
        'sources': [
            ('CES on Ball’s Lincoln record', 'https://cesfights.com/ces-boxing/kendrick-ball-jr-homecoming-ballys-lincoln/'),
            ('Worcester Guardian fight report and January date', 'https://theworcesterguardian.org/f/kendrick-ball-jr-to-fulfill-hometown-boxing-dream-at-dcu-center/'),
        ],
    },
    'two-arm-triangles-in-rock-springs': {
        'title': 'The Same Choke Won Twice in Rock Springs. One Took 42 Seconds.',
        'type': 'Feature',
        'state': 'wy',
        'sport': 'mma',
        'published_at': '2026-12-24T18:22:05+00:00',
        'published_on': '2026-12-24',
        'staff_pen_name': 'Jorge Ramos',
        'summary': 'Forty-two seconds into his fight at the Rock Springs Family Recreation Center, Garrett Lester was already done. Taylor Martin needed a second round to get to the very same finish.',
        'body': """Forty-two seconds into his fight at the Rock Springs Family Recreation Center, Garrett Lester was already done. Taylor Martin needed a second round to get to the very same finish.

Both men won with arm-triangles at Wyo Fight 4 on June 6. Lester caught Colby Frith 42 seconds into the first. Martin submitted John Michael Weed Jr. at 1:39 of the second. Put those two fights on a screen at the gym and I know exactly where I’d hit pause.

Find the moment the trapped elbow gets across the face. A fighter on his back can reach up to make a little room to breathe and wind up putting his own shoulder against one side of his neck. The fighter on top can use his head to hold that arm in place. By the time the crowd sees the squeeze, the fight over where the elbow goes may already be over.

That’s what makes the second fight worth digging up. Did Martin spend the first round trying to get that arm across? Did Weed give it to him trying to get off the floor in the second? The result sheet gives the time of the tap. I’d like to hear from Martin about the first time he felt the opening.

Those are the two conversations I’d want to have after watching the Rock Springs card again. Ask Lester how he got there so fast. Then ask Martin what he saw the second time out.""",
        'sources': [
            ('Wyoming Combat Sports Commission results via Combat Registry', 'https://combatreg.com/events/Wyo-Fight-4%3A35c35370-50a3-4390-a45a-32d42ec6c603'),
            ('Wyo Fight', 'https://www.wyofight.com/'),
        ],
    },
    'the-best-time-to-find-utahs-next-headliner-is-before-the-main-event': {
        'title': 'The Best Time to Find Utah’s Next Headliner Is Before the Main Event',
        'type': 'Feature',
        'state': 'ut',
        'sport': 'mma',
        'published_at': '2026-12-23T18:13:16+00:00',
        'published_on': '2026-12-23',
        'summary': "Kent Mafileo gave Salt Lake City the finish it came for. Talon Carvalho gave Utah fans a reason to start following the next one.",
        'body': """Talon Carvalho was on his third opponent in three weeks by the time Victor Flores accepted the fight. Fierce FC promoter Zack Partridge told Hotdog Fighting the matchup came together on Monday of fight week. On Saturday at the Salt Lake Masonic Temple, Carvalho submitted Flores with an arm-triangle choke 81 seconds into the first round.

Later that night, Kent Mafileo stopped Phillip Latu in the second. That was the fight Partridge had put at the top of the bill after looking for a heavyweight with the experience to test Mafileo and the reliability to make it to fight night. Fierce FC 55 got both stories in the same room. The established heavyweight delivered in the main event, and a fighter making his second pro appearance gave everybody a name to look for the next time they bought a ticket.

## The second win is where it gets interesting

Carvalho had already submitted Roberto Vela in his pro debut in Heber City. That one took him into the second round. Before the Flores fight, Partridge brought up Vela’s wrestling and jiu-jitsu background to explain why he put weight on the result. Against Flores, the interesting part was how little time Carvalho had to prepare for the man he actually fought.

What I want to see next is Carvalho against an opponent who gives him a full camp and makes him use more of it. Two submission wins tell us what happens when he gets to a finish. A longer fight would give us a better look at what he does when the first opening closes.

Mafileo’s next booking raises a different question. Partridge has cornered him since his amateur days and thinks he can compete at UFC level. Latu had already fought on Dana White’s Contender Series. Beating him gave Mafileo a result to put next to that argument. If the next call comes from Fierce, I’d like to see what kind of heavyweight Partridge brings in after Latu. If the call comes from somewhere bigger, Utah fans will know which fight helped him get it.

## A ticket for one fighter buys you the whole card

When Partridge talked to us about selling fights in Utah, he brought up ski trips and the things families can do for free. A hometown fighter can be the reason somebody chooses a night at the fights instead. Fierce’s ticket page lets buyers pick the fighter they’re coming to support. Once they’re in the building, they get a look at everybody else on the card.

Carvalho is a good example of what that can turn into. He was already fighting on Fierce cards as an amateur in 2023. A fan who bought a ticket to support somebody else that night could have seen Carvalho years before his first two professional wins. The next time Fierce puts him on a poster, that fan has a story to tell about where they first saw him.

## Where I’d look next

SteelFist has a Jan. 23 date at the Union Event Center in Salt Lake City. Fierce goes back to Heber City on Feb. 6, then returns to the Masonic Temple on March 13. Two weeks later, it’s in Idaho Falls, where Partridge told us crowds have kept turning out. That gives Utah fans a few different rooms to watch and more than one promotion to follow.

I’ll be looking for Mafileo’s next opponent and for the first person who can make Carvalho fight deep into a pro bout. But I’d also get there early in Heber. Two years from now, the fight you’re telling somebody about might be the one you watched while the main-event crowd was still finding its seats.""",
    },
    'the-next-washington-main-event-might-start-in-a-gym': {
        'title': 'The Next Washington Main Event Might Start in a Gym',
        'type': 'Feature',
        'state': 'wa',
        'sport': 'mma',
        'published_at': '2026-12-23T17:24:11+00:00',
        'published_on': '2026-12-23',
        'summary': "Patrick Benson won a main event that came together late in Suquamish. The next few cards, from Vancouver to Airway Heights, are a chance to see who earns that spot next.",
        'body': """Patrick Benson and Charon Spain spent the lead-up to COGA 95 on the same card, preparing for different opponents. Benson was lined up to fight Santiago Guzman. Our preview had Spain facing Malique Lee. By the time the main event came around in Suquamish, Benson and Spain were fighting each other.

Benson won by first-round submission and left Clearwater with COGA’s BMF belt. Spain had already won twice at Clearwater that year, both times by first-round submission. Here was a fighter who knew that room and had given the people in it good reason to expect a quick finish. They got one. It went Benson’s way.

A rebooking with Guzman would tell us something about the fight Benson originally prepared for. A fresh challenger would tell us what COGA wants to do with him now that he has the belt. There’s another good story on the same card. Cameron Cartier submitted Angelina Calpito in the second round to win the amateur flyweight title. I’d like to see who gets the first shot at Cartier. Washington fans who watched her win it already have a reason to come back for that fight.

## A January card at the gym

On Jan. 9, NorthWest Championship 32 brings MMA back to Fortitude Fitness Gym in Vancouver. The card also advertises tag-team jiu-jitsu and combat jiu-jitsu. The person behind it is Austin Springer, who submitted Giga Chikadze on Dana White’s Contender Series in 2018 and now runs Vancouver Elite MMA and NorthWest Championship.

Springer’s fight record is a good introduction. The more interesting thing to watch in January is what he’s built close to home. Fortitude hosted NorthWest Championship 31 in November and is doing it again less than two months later. That gives someone who went to the last show a chance to come back and see another card in a room they already know.

When the individual matchups are announced, I’ll be looking down the bill for someone getting an early amateur fight. A main event tells you who a promotion can count on to sell a show today. An early bout is where you can see who might give people a reason to buy a ticket six months from now.

## Two rooms in Airway Heights

The January calendar moves from Vancouver to ExciteFight at Muckleshoot in Auburn on Jan. 23, then to Conquest of the Cage at Northern Quest in Airway Heights on Jan. 30. Two weeks later, Total Fight League 11 is scheduled for Spokane Live at Spokane Tribe Resort & Casino, also in Airway Heights. The two shows near Spokane are at different venues, with their own cards and their own reasons to go.

Spokane Live is billing the February show around amateurs from Washington, Idaho, Montana, and Oregon. That’s the part I’m most interested in once the final pairings are out. A fighter can look good against familiar opposition and still have plenty to learn when someone comes over from a gym their team rarely sees. Those are the bouts that give you something to look for the next time either fighter is booked.

In Suquamish, Benson got a different opponent and came away with a belt. In Vancouver, Springer is putting on another card in the gym where he coaches. In Airway Heights, two shows in two weeks give fans a chance to follow fighters from around the Northwest without making two trips across the state. I’d start with the first few names on those cards. By the time one of them is closing a show, you’ll have a better story than the one on the poster.""",
    },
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
