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
    'ut-event-5910a20286b3695376': 'ut-fierce-fc-56',
    'fl-commission-cf5df368d077570614': 'fl-probox-kissimmee-2026-12-12',
    'registry-384b1ebc-9849-4799-9ef9-81378759eb62': 'tx-texas-fight-league-7',
    'nv-mma-a9889adf20793c75936e': 'nv-event-bf6380e36cfa3a3ba9',  # Tuff-N-Uff 160 at the Westgate
    'id-event-cda32aa1d987170202': 'id-fierce-fc-2027-03-27',
}

ALIASES_BY_EVENT = {}
for alias, primary in REGIONAL_EVENT_ALIASES.items():
    ALIASES_BY_EVENT.setdefault(primary, []).append(alias)
