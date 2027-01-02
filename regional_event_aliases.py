"""Verified duplicate event slugs and their primary Regional pages."""

REGIONAL_EVENT_ALIASES = {
    'ak-event-9445515db0ec12ca16': 'registry-fd7c4405-29b0-43c2-b067-1dbb5bfdf23f',
    'registry-399dcc25-39ab-44ee-baba-4e1d02354e5e': 'mma-559-fights-130-mun6f9ok',
    'registry-af077c66-ec78-4459-92ba-0da34e128ab5': 'mma-ssp-mma-l1919',
    'registry-8e05d4c2-5d9c-4c73-bc4c-491da3a89fa2': 'battle-at-the-hive-5',
    'registry-d8c4681c-136b-496b-9542-3f9d33669228': 'mma-unf-37-mv5sus8m',
    'in-commission-ada71f7604380cfa47': 'registry-466b776f-215c-44e6-856f-7e0b36b45763',
    'registry-6e243394-93da-4103-b4aa-c53e44706cdb': 'registry-563d5c26-3b9d-4d68-9dfa-30414097da6f',
    'registry-bf025afe-c1a7-4c47-9e71-a48ee56c5f20': 'nj-cffc-163',
    'registry-b5b8418a-98b9-43fa-90e6-ce460d7d74fa': 'or-rumble-at-the-roseland-136',
    'registry-b6e50a5a-c011-4c87-af3e-03737b1bc3e0': 'pa-art-of-war-50',
    'registry-37e4ce43-f438-45f1-9a18-7ba10db17d6f': 'ut-steelfist-fight-night-2027-01-23',
    'ut-event-891b6a3a425e12465d': 'ut-fierce-fc-2027-03-13',
    'registry-a3ef0593-9238-4733-ba63-6f404c6baafe': 'ut-fierce-fc-55',
    'registry-c647094b-3653-4a92-81a6-4bcc3a969875': 'wa-coga-95',
    'wv-event-190ed045a21846064d': 'registry-4c40957b-b74e-468b-9381-30000515bed0',
    'wa-event-1968d31f12d201b4ea': 'wa-wfc-200-ilani',
    'wa-event-20dd839bea0dd252e7': 'wa-wfc-202-emerald-queen',
    'ia-event-112a3519c89631f620': 'registry-67089f96-8bb9-4924-86c2-e7673821ce23',
    'ut-event-cfc017029da4a6b675': 'ut-fierce-fc-55',
    'ut-event-5910a20286b3695376': 'registry-4b6c5fff-e6e3-4565-8193-1a70e2476cf5',
    'fl-commission-cf5df368d077570614': 'fl-probox-kissimmee-2026-12-12',
    'registry-384b1ebc-9849-4799-9ef9-81378759eb62': 'tx-texas-fight-league-7',
    'nv-mma-a9889adf20793c75936e': 'nv-event-bf6380e36cfa3a3ba9',  # Tuff-N-Uff 160 at the Westgate
    'id-event-cda32aa1d987170202': 'id-fierce-fc-2027-03-27',
}

# Reviewed January 1, 2027. These are event-specific links, including the
# separate pro and amateur registration sheets for the same ticketed show.
REVIEWED_2027_01_01 = {
    # Upcoming cards
    'ca-event-ed0760480251c06fee': 'mma-559-fights-130-mun6f9ok',
    'registry-b2f82666-062f-47e0-a071-89a1cb798f93': 'mma-fxc-mma-mw5k3ndt',
    'ca-tkotix-c8df67f5e7e7f4eae7': 'mma-a1-combat-prospect-series-4-mxfb31kn',
    'registry-ee862a0c-93be-48fc-9fae-052017b8df22': 'mma-fxc-mma-mw5jtd29',
    'registry-3bd08346-7dee-4574-9e4f-2e5b3da954df': 'mma-559-fights-130-l1932',
    'ca-tkotix-62beb886644f9ca687': 'mma-zhong-luo-cage-fight-series-l1933',
    'in-tkotix-51de95a35ebd366d64': 'registry-3f0d5304-5504-4733-9368-a4c78d0f4cd8',
    'mo-event-7803a50f1d4b66f184': 'registry-abfac81f-0b49-4090-8601-fc35b44bf501',
    'nd-event-2e876b3f2e8a085ed4': 'registry-f2221833-0b0e-46f1-b441-e2e73d0eee00',
    'nj-commission-14425d64c3a21a55e5': 'nj-brick-city-fight-night-8',
    'tx-commission-mma-9add5ac3b012b53dc0': 'tx-fury-fc-127',
    'tx-commission-mma-a55f42d5e80da4ddfa': 'registry-48177c37-6fab-4613-88dc-d371d5d7f6e0',
    'tx-commission-mma-d3bc5e11f1449b776b': 'tx-peak-fighting-56',
    'tx-commission-mma-8b46c50bdf15a7b74a': 'tx-peak-fighting-56',
    'registry-fcbcdc07-53d3-4dbe-b9af-3a98e9b8298e': 'registry-2fe0ed49-ad0b-400f-b743-845724236346',
    'tx-commission-mma-21181ce6c42e39c260': 'registry-2fe0ed49-ad0b-400f-b743-845724236346',
    'tx-commission-mma-ccd1f9fcbf0e41a0c6': 'registry-2fe0ed49-ad0b-400f-b743-845724236346',
    'tx-fury-amateur-series-63': 'registry-8099e1b7-a0b4-49e3-8105-a2c8b3abd328',
    'tx-commission-mma-18b9ccc8b6e75750f6': 'registry-8099e1b7-a0b4-49e3-8105-a2c8b3abd328',
    'tx-event-9037d0dc5dcb78258d': 'registry-29663d7c-4613-4eb7-a7fc-adb1402e9cb5',
    'ut-fierce-fc-56': 'registry-4b6c5fff-e6e3-4565-8193-1a70e2476cf5',
    'wa-tfl-mma-11': 'registry-19558c30-5624-43c5-acd3-ed6ac36ceff9',
    'wa-event-4b73b5fcd1aebc7217': 'wa-coga-96',
    'wi-commission-a4e676bdb013386779': 'registry-83468c32-2b99-429a-ab8c-f47129ef8f2a',
    'wi-commission-551335d83ffec9bb52': 'registry-a58bee4b-7f52-473b-a489-9f963cd1093f',
    # December results
    'fl-commission-bbfd9865e03d8b353f': 'fl-boxlab-project-series-2026-12-10',
    'fl-commission-993534909335adb940': 'fl-gamebred-13-miami-mayhem',
    'fl-commission-25b0c4abf552ead367': 'fl-bkfc-97-hollywood',
    'fl-commission-bd6accdfb8ae31dd1e': 'fl-iba-bare-knuckle-7',
    'nv-event-5dc6b67084831e7e30': 'nv-lfa-248',
}
REGIONAL_EVENT_ALIASES.update(REVIEWED_2027_01_01)

ALIASES_BY_EVENT = {}
for alias, primary in REGIONAL_EVENT_ALIASES.items():
    ALIASES_BY_EVENT.setdefault(primary, []).append(alias)
