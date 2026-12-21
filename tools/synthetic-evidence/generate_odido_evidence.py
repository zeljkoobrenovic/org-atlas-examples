#!/usr/bin/env python3
"""Generate SYNTHETIC evidence for the illustrative Odido architecture.

Writes evidence files in the Productscape fragment format (plus `subjects` and fact
`key`s) to _config/atlases/odido/evidence/, reading the portfolio view's sources from
../ea-examples and the links from links.json. Everything here is
invented: account names, costs, repositories, commit counts, incidents, licence counts
and head counts are plausible numbers derived from the EA model with a fixed seed, plus
a few deliberately planted findings so the reconciliation view has something to show:

- cost rising on an application marked eliminate (campaign manager)
- active development on applications marked eliminate (Sitecore, Tele2 BSS customisations)
- active development on containment technology (Java 8 / WebLogic stacks)
- cloud cost on an application modelled without cloud hosting (value-brand BSS analytics)
- repositories built by a different team than the owning unit
- unhealthy applications (P1 incidents) including an invest-rated one
- low SaaS licence utilisation
- orphan cloud accounts and repositories that map to nothing in either model
- applications with no observed footprint at all

People data is aggregated to organization units; there are no individual records.
Run from the org-atlas-examples root: python3 tools/synthetic-evidence/generate_odido_evidence.py
"""
import datetime
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT.parent / 'ea-examples/_config/architectures/telecom/odido'  # the portfolio view's sources
ATLAS = ROOT / '_config/atlases/odido'
OUT = ATLAS / 'evidence'
GENERATED_AT = '2026-12-15T06:00:00Z'
TODAY = datetime.date(2026, 12, 15)
rng = random.Random(20261215)


def load(relative):
    return json.loads((ARCH / relative).read_text(encoding='utf-8'))


apps = [a for d in load('applications/applications.json')['domains'] for a in d['applications']]
tech = {t['id']: t for c in load('technology/technology.json')['categories'] for t in c['components']}
shared = json.loads((ATLAS / 'links.json').read_text(encoding='utf-8'))
bricks_by_app = {}
for mapping in shared['brickLinks']:
    for app_id in mapping.get('applicationIds', []):
        bricks_by_app.setdefault(app_id, []).append(mapping['brickId'])

BAND = {'S': (2_000, 6_000), 'M': (8_000, 25_000), 'L': (30_000, 70_000), 'XL': (90_000, 180_000)}
RUNTIMES = {'tech-java', 'tech-java8', 'tech-nodejs', 'tech-react', 'tech-dotnet', 'tech-mobile-native', 'tech-weblogic'}
LANGUAGE = {'tech-java': 'Java', 'tech-java8': 'Java', 'tech-nodejs': 'TypeScript', 'tech-react': 'TypeScript',
            'tech-dotnet': 'C#', 'tech-mobile-native': 'Swift / Kotlin', 'tech-weblogic': 'Java'}
NOT_OBSERVED = {'app-planning', 'app-settlement', 'app-lawful-intercept', 'app-nba'}  # no footprint found


def fact(key, label, value, summable=False, unit=''):
    item = {'key': key, 'label': label, 'value': value}
    if summable:
        item['summable'] = True
    if unit:
        item['unit'] = unit
    return item


def money(low, high):
    return round(rng.uniform(low, high), -1)


def hosting(app):
    kinds = {tech[t].get('hosting') for t in app.get('technologyIds', []) if t in tech}
    return kinds


def write(name, source, fragments, summary):
    OUT.mkdir(parents=True, exist_ok=True)
    doc = {'config': {'generated_at': GENERATED_AT, 'source': source, 'synthetic': True,
                      'note': 'Synthetic evidence invented for the illustrative Odido architecture.',
                      'summary': summary}, 'fragments': fragments}
    (OUT / name).write_text(json.dumps(doc, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{name}: {len(fragments)} fragments')


# ---------------------------------------------------------------- cloud accounts (AWS)
cloud = []
for app in apps:
    if app['id'] in NOT_OBSERVED or app['kind'] == 'saas' or app.get('lifecycle') == 'planned':
        continue
    if 'public-cloud' not in hosting(app):
        continue
    low, high = BAND[app['costBand']]
    monthly = money(low * 0.5, high * 0.6)
    trend = round(rng.uniform(-6, 9), 1)
    account = 'odido-' + app['id'].removeprefix('app-')
    cloud.append({'id': f'aws/{account}', 'type': 'aws-account-cost', 'icon': 'evidence-aws.png', 'title': account,
                  'description': f'AWS account for {app["name"]} (prod and non-prod).',
                  'facts': [fact('monthlyCost', 'monthly cost', monthly, True, 'EUR'),
                            fact('costTrend3m', 'cost trend 3 months', trend, unit='%'),
                            fact('latestMonth', 'latest month', '2026-11')],
                  'links': [], 'tags': ['aws', 'account-cost'],
                  'subjects': [f'portfolio:{app["id"]}', 'portfolio:tech-aws']})
cloud += [
    {'id': 'aws/odido-campaign-legacy-export', 'type': 'aws-account-cost', 'icon': 'evidence-aws.png',
     'title': 'odido-campaign-legacy-export', 'description': 'Nightly campaign exports from the legacy campaign manager.',
     'facts': [fact('monthlyCost', 'monthly cost', 9_840, True, 'EUR'), fact('costTrend3m', 'cost trend 3 months', 18.4, unit='%'),
               fact('latestMonth', 'latest month', '2026-11')],
     'links': [], 'tags': ['aws', 'account-cost'], 'subjects': ['portfolio:app-campaign-legacy', 'portfolio:tech-aws']},
    {'id': 'aws/odido-ben-simpel-analytics', 'type': 'aws-account-cost', 'icon': 'evidence-aws.png',
     'title': 'odido-ben-simpel-analytics', 'description': 'Analytics side-car of the value-brand BSS.',
     'facts': [fact('monthlyCost', 'monthly cost', 6_420, True, 'EUR'), fact('costTrend3m', 'cost trend 3 months', 4.0, unit='%'),
               fact('latestMonth', 'latest month', '2026-11')],
     'links': [], 'tags': ['aws', 'account-cost'], 'subjects': ['portfolio:app-value-bss', 'portfolio:tech-aws']},
]
for account, monthly in (('odido-sandbox-data-science', 7_310), ('odido-hackathon-2025', 1_980), ('t2-migration-staging', 12_650),
                         ('marketing-microsites', 3_240), ('odido-poc-genai', 5_870), ('legacy-billing-export', 2_410)):
    cloud.append({'id': f'aws/{account}', 'type': 'aws-account-cost', 'icon': 'evidence-aws.png', 'title': account,
                  'description': 'No owner tag; not linked to any modelled application or product.',
                  'facts': [fact('monthlyCost', 'monthly cost', monthly, True, 'EUR'),
                            fact('costTrend3m', 'cost trend 3 months', round(rng.uniform(-3, 12), 1), unit='%'),
                            fact('latestMonth', 'latest month', '2026-11')],
                  'links': [], 'tags': ['aws', 'account-cost', 'untagged'], 'subjects': []})
write('cloud-accounts.json', 'synthetic: AWS Cost Explorer export by linked account', cloud,
      {'accounts': len(cloud), 'latest_month': '2026-11'})

# ---------------------------------------------------------------- data-centre chargeback
dc = []
for app in apps:
    if app['id'] in NOT_OBSERVED or app['kind'] == 'saas' or app.get('lifecycle') == 'planned':
        continue
    on_prem = {'on-premises', 'private-cloud'} & hosting(app)
    if not on_prem:
        continue
    low, high = BAND[app['costBand']]
    techs = [t for t in app.get('technologyIds', []) if tech.get(t, {}).get('hosting') in ('on-premises', 'private-cloud')]
    dc.append({'id': f'dc/{app["id"].removeprefix("app-")}', 'type': 'datacentre-chargeback', 'icon': 'evidence-dc.png',
               'title': app['name'], 'description': 'Monthly internal chargeback for data-centre and private-cloud capacity.',
               'facts': [fact('monthlyCost', 'monthly chargeback', money(low * 0.4, high * 0.7), True, 'EUR'),
                         fact('vcpu', 'vCPU', rng.choice([16, 32, 48, 64, 96, 128, 256])),
                         fact('storageTb', 'storage', round(rng.uniform(0.5, 40), 1), unit='TB')],
               'links': [], 'tags': ['datacentre', 'chargeback'],
               'subjects': [f'portfolio:{app["id"]}'] + [f'portfolio:{t}' for t in techs[:2]]})
write('datacentre-chargeback.json', 'synthetic: IT finance chargeback ledger', dc, {'applications': len(dc)})

# ---------------------------------------------------------------- SaaS subscriptions
SEATS = {'app-salesforce': (1_400, 1_210), 'app-b2b-cpq': (120, 52), 'app-cms': (60, 47), 'app-servicenow-csm': (2_600, 2_380),
         'app-genesys': (2_200, 2_050), 'app-coupa': (900, 410), 'app-workday': (5_400, 5_150), 'app-field-service': (350, 301),
         'app-uc': (5_600, 5_020), 'app-bi': (1_100, 640), 'app-grc': (140, 118), 'app-iga': (5_600, 5_400)}
saas = []
for app in apps:
    if app['kind'] != 'saas' or app.get('lifecycle') == 'planned' or app['id'] in NOT_OBSERVED:
        continue
    low, high = BAND[app['costBand']]
    facts = [fact('annualCost', 'annual subscription', money(low * 10, high * 12), True, 'EUR')]
    if app['id'] in SEATS:
        seats, active = SEATS[app['id']]
        facts += [fact('seats', 'licensed seats', seats), fact('activeUsers90d', 'active users (90 days)', active)]
    else:
        facts.append(fact('pricing', 'pricing model', 'consumption'))
    saas.append({'id': f'saas/{app["id"].removeprefix("app-")}', 'type': 'saas-subscription', 'icon': 'evidence-saas.png',
                 'title': app['name'], 'description': f'{app.get("vendor", "")} subscription.', 'facts': facts,
                 'links': [], 'tags': ['saas', 'licence'], 'subjects': [f'portfolio:{app["id"]}']})
write('saas-subscriptions.json', 'synthetic: procurement contract register and SSO usage logs', saas, {'subscriptions': len(saas)})

# ---------------------------------------------------------------- source code
PLANTED = {  # app id -> (repo name, commits in 90 days, team override)
    'app-sitecore': ('odido-sitecore-site', 140, None),
    'app-tele2-bss': ('tele2-bss-extensions', 64, None),
    'app-tmo-bss': ('tmo-bss-customisations', 85, None),
    'app-fixed-bss': ('thuis-fixed-bss', 72, None),
    'app-value-bss': ('value-brands-bss', 46, None),
    'app-serviceability': ('serviceability-hub', 118, 'org-wholesale'),
    'app-notification-hub': ('notification-hub', 96, 'org-it'),
}
repos = []
for app in apps:
    if app['id'] in NOT_OBSERVED or app.get('lifecycle') == 'planned' and app['id'] != 'app-storefront':
        continue
    if app['kind'] not in ('custom', 'platform', 'open-source') and app['id'] not in PLANTED:
        continue
    runtimes = [t for t in app.get('technologyIds', []) if t in RUNTIMES] or ['tech-java']
    names = [PLANTED[app['id']][0]] if app['id'] in PLANTED else [app['id'].removeprefix('app-') + suffix for suffix in
                                                                ([''] if app['kind'] != 'custom' else ['', '-api'][:rng.choice([1, 2])])]
    for index, name in enumerate(names):
        if app['id'] in PLANTED and index == 0:
            commits, team = PLANTED[app['id']][1], PLANTED[app['id']][2] or app['ownerId']
        else:
            base = {'invest': (40, 260), 'tolerate': (2, 18), 'migrate': (4, 22), 'eliminate': (0, 6)}[app.get('time', 'tolerate')]
            commits, team = rng.randint(*base), app['ownerId']
        last = TODAY - datetime.timedelta(days=rng.randint(0, 4) if commits > 20 else rng.randint(6, 80))
        subjects = [f'portfolio:{app["id"]}', f'portfolio:{runtimes[0]}', f'portfolio:{team}'] + [f'product:brick/{b}' for b in bricks_by_app.get(app['id'], [])[:2]]
        repos.append({'id': f'repo/{name}', 'type': 'source-code-repository', 'icon': 'evidence-code.png', 'title': name,
                      'description': f'Source repository of {app["name"]}.',
                      'facts': [fact('language', 'main language', LANGUAGE.get(runtimes[0], 'Java')),
                                fact('kloc', 'size', round(rng.uniform(8, 420), 1), True, 'kLOC'),
                                fact('commits90d', 'commits (90 days)', commits, True),
                                fact('contributors90d', 'contributors (90 days)', max(1, commits // rng.randint(6, 14)) if commits else 0),
                                fact('lastCommit', 'last commit', last.isoformat()),
                                fact('team', 'owning team', team)],
                      'links': [], 'tags': ['source-code'], 'subjects': subjects})
for name, commits in (('odido-scripts', 31), ('hackathon-2025-ai-bill-explainer', 0), ('t2-migration-tools', 58),
                      ('marketing-microsite-kit', 12), ('genai-poc-care-summaries', 44), ('legacy-billing-export', 3),
                      ('network-lab-automation', 19)):
    repos.append({'id': f'repo/{name}', 'type': 'source-code-repository', 'icon': 'evidence-code.png', 'title': name,
                  'description': 'No CODEOWNERS entry; not linked to any modelled application or brick.',
                  'facts': [fact('language', 'main language', rng.choice(['Python', 'TypeScript', 'Java', 'Go'])),
                            fact('kloc', 'size', round(rng.uniform(1, 60), 1), True, 'kLOC'),
                            fact('commits90d', 'commits (90 days)', commits, True),
                            fact('contributors90d', 'contributors (90 days)', max(1, commits // 8) if commits else 0),
                            fact('lastCommit', 'last commit', (TODAY - datetime.timedelta(days=rng.randint(1, 200))).isoformat())],
                  'links': [], 'tags': ['source-code', 'unowned'], 'subjects': []})
write('source-code.json', 'synthetic: source-code analysis of the GitLab group', repos, {'repositories': len(repos)})

# ---------------------------------------------------------------- incidents
PLANTED_P1 = {'app-tmo-bss': 5, 'app-legacy-inventory': 4, 'app-dbss': 4, 'app-mediation': 6}
incidents = []
for app in apps:
    if app['id'] in NOT_OBSERVED or app.get('lifecycle') == 'planned':
        continue
    if app.get('criticality') not in ('mission-critical', 'business-critical') and app['id'] not in PLANTED_P1:
        continue
    p1 = PLANTED_P1.get(app['id'], rng.choice([0, 0, 0, 1, 1, 2]))
    incidents.append({'id': f'itsm/{app["id"].removeprefix("app-")}', 'type': 'itsm-incidents', 'icon': 'evidence-itsm.png',
                      'title': app['name'], 'description': 'Major incidents in the last 90 days.',
                      'facts': [fact('p1Incidents90d', 'P1 incidents (90 days)', p1, True),
                                fact('p2Incidents90d', 'P2 incidents (90 days)', p1 * 2 + rng.randint(0, 6), True),
                                fact('mttrHours', 'mean time to restore', round(rng.uniform(1.5, 9) + p1, 1), unit='h')],
                      'links': [], 'tags': ['itsm', 'incidents'], 'subjects': [f'portfolio:{app["id"]}']})
write('incidents.json', 'synthetic: ServiceNow ITSM major-incident report', incidents, {'applications': len(incidents)})

# ---------------------------------------------------------------- organization (aggregated, no individuals)
units = []


def walk(nodes):
    for node in nodes:
        units.append(node)
        walk(node.get('children', []) or node.get('units', []) or [])


walk(load('business/organization.json')['units'])
teams = []
for unit in units:
    if unit['id'] == 'org-odido':
        continue
    headcount = rng.randint(25, 420)
    engineering = unit['id'] in ('org-it', 'org-network', 'org-data-office', 'org-security', 'org-ea', 'org-technology')
    engineers = round(headcount * (rng.uniform(0.55, 0.85) if engineering else rng.uniform(0.0, 0.12)))
    teams.append({'id': f'org/{unit["id"].removeprefix("org-")}', 'type': 'org-unit-headcount', 'icon': 'evidence-people.png',
                  'title': unit['name'], 'description': 'Aggregated head count; no individual records.',
                  'facts': [fact('headcount', 'head count', headcount, True), fact('engineers', 'engineers', engineers, True),
                            fact('contractorShare', 'contractor share', round(rng.uniform(0.05, 0.45), 2))],
                  'links': [], 'tags': ['people', 'aggregated'], 'subjects': [f'portfolio:{unit["id"]}']})
write('organization.json', 'synthetic: Workday head count, aggregated per organization unit', teams, {'units': len(teams)})
