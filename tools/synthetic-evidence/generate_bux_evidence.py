#!/usr/bin/env python3
"""Generate SYNTHETIC evidence for the illustrative BUX architecture.

Writes evidence files in the Productscape fragment format (plus `subjects` and fact
`key`s) to _config/atlases/bux/evidence/, reading the portfolio view's sources from
../ea-examples and the links from links.json. Everything here is invented: account
names, costs, repositories, commit counts, incidents, licence counts and head counts are
plausible numbers derived from the EA model with a fixed seed, plus a few deliberately
planted findings so the reconciliation view has something to show:

- cost rising on applications marked eliminate (legacy subscription manager, crypto run-off ledger)
- active development on applications marked eliminate (subscription manager, reconciliation scripts)
- active development on containment technology (Java 8 services on self-managed EC2)
- cloud cost on applications modelled without cloud hosting (HR analytics, clearing bridge)
- repositories built by a different team than the owning unit
- unhealthy applications (P1 incidents), including invest-rated ones
- low SaaS licence utilisation
- orphan cloud accounts and repositories that map to nothing in either model
- applications with no observed footprint at all

People data is aggregated to organization units; there are no individual records.
Run from the org-atlas-examples root: python3 tools/synthetic-evidence/generate_bux_evidence.py
"""
import datetime
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT.parent / 'ea-examples/_config/architectures/financial-services/bux'  # the portfolio view's sources
ATLAS = ROOT / '_config/atlases/bux'
OUT = ATLAS / 'evidence'
GENERATED_AT = '2026-12-15T06:00:00Z'
TODAY = datetime.date(2026, 12, 15)
GROUP = 'org-abn-group'
rng = random.Random(20261222)


def load(relative):
    return json.loads((ARCH / relative).read_text(encoding='utf-8'))


apps = [a for d in load('applications/applications.json')['domains'] for a in d['applications']]
tech = {t['id']: t for c in load('technology/technology.json')['categories'] for t in c['components']}
links = json.loads((ATLAS / 'links.json').read_text(encoding='utf-8'))
bricks_by_app = {}
for mapping in links['brickLinks']:
    for app_id in mapping.get('applicationIds', []):
        bricks_by_app.setdefault(app_id, []).append(mapping['brickId'])

BAND = {'S': (1_500, 5_000), 'M': (6_000, 18_000), 'L': (20_000, 55_000), 'XL': (60_000, 120_000)}
RUNTIMES = {'tech-kotlin', 'tech-java8', 'tech-nodejs', 'tech-python', 'tech-mobile-native', 'tech-react',
            'tech-wordpress', 'tech-retool', 'tech-keycloak'}
LANGUAGE = {'tech-kotlin': 'Kotlin', 'tech-java8': 'Java', 'tech-nodejs': 'TypeScript', 'tech-python': 'Python',
            'tech-mobile-native': 'Swift / Kotlin', 'tech-react': 'TypeScript', 'tech-wordpress': 'PHP',
            'tech-retool': 'JavaScript', 'tech-keycloak': 'Java'}
NOT_OBSERVED = {'app-prudential-reporting', 'app-treasury-sheets', 'app-ea-repository', 'app-model-portfolio'}  # no footprint found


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
    return {tech[t].get('hosting') for t in app.get('technologyIds', []) if t in tech}


def observed(app):
    return app['id'] not in NOT_OBSERVED and app.get('lifecycle') != 'planned'


def write(name, source, fragments, summary):
    OUT.mkdir(parents=True, exist_ok=True)
    doc = {'config': {'generated_at': GENERATED_AT, 'source': source, 'synthetic': True,
                      'note': 'Synthetic evidence invented for the illustrative BUX architecture.',
                      'summary': summary}, 'fragments': fragments}
    (OUT / name).write_text(json.dumps(doc, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{name}: {len(fragments)} fragments')


def aws(account, description, monthly, trend, subjects, tags=('aws', 'account-cost')):
    return {'id': f'aws/{account}', 'type': 'aws-account-cost', 'icon': 'evidence-aws.png', 'title': account,
            'description': description,
            'facts': [fact('monthlyCost', 'monthly cost', monthly, True, 'EUR'),
                      fact('costTrend3m', 'cost trend 3 months', trend, unit='%'),
                      fact('latestMonth', 'latest month', '2026-11')],
            'links': [], 'tags': list(tags), 'subjects': subjects}


# ---------------------------------------------------------------- cloud accounts (AWS)
PLANTED_TREND = {'app-subscription-legacy': 16.8, 'app-crypto-ledger': 12.5}  # eliminate, yet cost rising
cloud = []
for app in apps:
    if not observed(app) or app['kind'] == 'saas' or app['ownerId'] == GROUP or 'public-cloud' not in hosting(app):
        continue
    low, high = BAND[app['costBand']]
    account = 'bux-' + app['id'].removeprefix('app-')
    cloud.append(aws(account, f'AWS account for {app["name"]} (prod and non-prod).', money(low * 0.5, high * 0.6),
                     PLANTED_TREND.get(app['id'], round(rng.uniform(-6, 8), 1)), [f'portfolio:{app["id"]}', 'portfolio:tech-aws']))
cloud += [
    aws('bux-people-analytics', 'Head-count dashboards fed from HR Suite exports.', 2_860, 5.1,
        ['portfolio:app-hr-suite', 'portfolio:tech-aws']),
    aws('bux-clearing-sftp-bridge', 'File bridge between BUX services and the group clearing platform.', 4_420, 9.3,
        ['portfolio:app-clearing-platform', 'portfolio:tech-aws']),
]
for account, monthly in (('bux-sandbox-quant', 3_940), ('bux-hackathon-2026', 760), ('bux-zero-legacy-exports', 1_520),
                         ('marketing-landing-pages', 1_180), ('bux-genai-poc', 2_730), ('crypto-ops-tools', 640)):
    cloud.append(aws(account, 'No owner tag; not linked to any modelled application or product.', monthly,
                     round(rng.uniform(-3, 14), 1), [], ('aws', 'account-cost', 'untagged')))
write('cloud-accounts.json', 'synthetic: AWS Cost Explorer export by linked account', cloud,
      {'accounts': len(cloud), 'latest_month': '2026-11'})

# ---------------------------------------------------------------- ABN AMRO group recharges
recharges = []
for app in apps:
    if app['ownerId'] != GROUP or not observed(app):
        continue
    low, high = BAND[app['costBand']]
    recharges.append({'id': f'group/{app["id"].removeprefix("app-")}', 'type': 'group-recharge', 'icon': 'evidence-dc.png',
                      'title': app['name'], 'description': 'Monthly intra-group service recharge from ABN AMRO.',
                      'facts': [fact('monthlyCost', 'monthly recharge', money(low * 0.8, high * 1.1), True, 'EUR'),
                                fact('basis', 'charging basis', 'per settled trade and per account')],
                      'links': [], 'tags': ['group', 'recharge'], 'subjects': [f'portfolio:{app["id"]}']})
recharges += [
    {'id': 'group/landing-zone-onboarding', 'type': 'group-recharge', 'icon': 'evidence-dc.png',
     'title': 'Group cloud landing zone onboarding', 'description': 'Onboarding fee for the group Azure landing zone ahead of Transition 1.',
     'facts': [fact('monthlyCost', 'monthly recharge', 6_200, True, 'EUR'), fact('basis', 'charging basis', 'fixed fee')],
     'links': [], 'tags': ['group', 'recharge'], 'subjects': ['portfolio:tech-abn-landing-zone']},
    {'id': 'group/shared-compliance-services', 'type': 'group-recharge', 'icon': 'evidence-dc.png',
     'title': 'Group compliance shared services', 'description': 'Recharge for group compliance advisory; no cost centre mapping.',
     'facts': [fact('monthlyCost', 'monthly recharge', 8_900, True, 'EUR'), fact('basis', 'charging basis', 'allocation key')],
     'links': [], 'tags': ['group', 'recharge', 'unallocated'], 'subjects': []},
]
write('group-recharges.json', 'synthetic: ABN AMRO intra-group recharge statement', recharges, {'lines': len(recharges)})

# ---------------------------------------------------------------- SaaS subscriptions
SEATS = {'app-support-desk': (180, 164), 'app-hr-suite': (290, 276), 'app-workplace': (320, 301),
         'app-workforce-iam': (320, 309), 'app-grc': (40, 17), 'app-finance-erp': (25, 22), 'app-market-data': (45, 26)}
saas = []
for app in apps:
    if app['kind'] != 'saas' or not observed(app):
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
    'app-subscription-legacy': ('subscription-manager', 54, None),
    'app-recon-legacy': ('recon-scripts', 72, None),
    'app-execution-gateway': ('execution-gateway', 88, None),
    'app-client-money-ledger': ('client-money-ledger', 61, None),
    'app-tax-engine': ('tax-engine', 47, 'org-trading-team'),
    'app-ops-workbench': ('ops-workbench', 93, 'org-platform'),
}
repos = []
for app in apps:
    if not observed(app):
        continue
    if app['kind'] not in ('custom', 'platform', 'open-source') and app['id'] not in PLANTED:
        continue
    runtimes = [t for t in app.get('technologyIds', []) if t in RUNTIMES]
    if app['ownerId'] == GROUP or not runtimes and app['id'] not in PLANTED:
        continue  # group platforms and configured platforms have no BUX code
    runtimes = runtimes or ['tech-kotlin']
    names = [PLANTED[app['id']][0]] if app['id'] in PLANTED else [app['id'].removeprefix('app-') + suffix for suffix in
                                                                ([''] if app['kind'] != 'custom' else ['', '-api'][:rng.choice([1, 2])])]
    for index, name in enumerate(names):
        if app['id'] in PLANTED and index == 0:
            commits, team = PLANTED[app['id']][1], PLANTED[app['id']][2] or app['ownerId']
        else:
            base = {'invest': (40, 240), 'tolerate': (2, 18), 'migrate': (4, 22), 'eliminate': (0, 6)}[app.get('time', 'tolerate')]
            commits, team = rng.randint(*base), app['ownerId']
        last = TODAY - datetime.timedelta(days=rng.randint(0, 4) if commits > 20 else rng.randint(6, 80))
        subjects = ([f'portfolio:{app["id"]}', f'portfolio:{runtimes[0]}', f'portfolio:{team}'] +
                    [f'product:brick/{b}' for b in bricks_by_app.get(app['id'], [])[:2]])
        repos.append({'id': f'repo/{name}', 'type': 'source-code-repository', 'icon': 'evidence-code.png', 'title': name,
                      'description': f'Source repository of {app["name"]}.',
                      'facts': [fact('language', 'main language', LANGUAGE.get(runtimes[0], 'Kotlin')),
                                fact('kloc', 'size', round(rng.uniform(5, 260), 1), True, 'kLOC'),
                                fact('commits90d', 'commits (90 days)', commits, True),
                                fact('contributors90d', 'contributors (90 days)', max(1, commits // rng.randint(6, 14)) if commits else 0),
                                fact('lastCommit', 'last commit', last.isoformat()),
                                fact('team', 'owning team', team)],
                      'links': [], 'tags': ['source-code'], 'subjects': subjects})
for name, commits in (('bux-scripts', 26), ('hackathon-2026-portfolio-coach', 0), ('zero-legacy-exports', 4),
                      ('marketing-landing-pages', 15), ('genai-poc-support-replies', 39), ('crypto-ops-tools', 2)):
    repos.append({'id': f'repo/{name}', 'type': 'source-code-repository', 'icon': 'evidence-code.png', 'title': name,
                  'description': 'No CODEOWNERS entry; not linked to any modelled application or brick.',
                  'facts': [fact('language', 'main language', rng.choice(['Python', 'TypeScript', 'Kotlin', 'Go'])),
                            fact('kloc', 'size', round(rng.uniform(1, 40), 1), True, 'kLOC'),
                            fact('commits90d', 'commits (90 days)', commits, True),
                            fact('contributors90d', 'contributors (90 days)', max(1, commits // 8) if commits else 0),
                            fact('lastCommit', 'last commit', (TODAY - datetime.timedelta(days=rng.randint(1, 200))).isoformat())],
                  'links': [], 'tags': ['source-code', 'unowned'], 'subjects': []})
write('source-code.json', 'synthetic: source-code analysis of the GitHub organisation', repos, {'repositories': len(repos)})

# ---------------------------------------------------------------- incidents
PLANTED_P1 = {'app-execution-gateway': 5, 'app-client-money-ledger': 4, 'app-oms': 4, 'app-psp': 3}
incidents = []
for app in apps:
    if not observed(app):
        continue
    if app.get('criticality') not in ('mission-critical', 'business-critical') and app['id'] not in PLANTED_P1:
        continue
    p1 = PLANTED_P1.get(app['id'], rng.choice([0, 0, 0, 0, 1, 1, 2]))
    incidents.append({'id': f'itsm/{app["id"].removeprefix("app-")}', 'type': 'itsm-incidents', 'icon': 'evidence-itsm.png',
                      'title': app['name'], 'description': 'Major incidents in the last 90 days.',
                      'facts': [fact('p1Incidents90d', 'P1 incidents (90 days)', p1, True),
                                fact('p2Incidents90d', 'P2 incidents (90 days)', p1 * 2 + rng.randint(0, 5), True),
                                fact('mttrHours', 'mean time to restore', round(rng.uniform(0.8, 5) + p1, 1), unit='h')],
                      'links': [], 'tags': ['incidents'], 'subjects': [f'portfolio:{app["id"]}']})
write('incidents.json', 'synthetic: incident.io major-incident report', incidents, {'applications': len(incidents)})

# ---------------------------------------------------------------- organization (aggregated, no individuals)
units = []


def walk(nodes):
    for node in nodes:
        units.append(node)
        walk(node.get('children', []) or [])


walk(load('business/organization.json')['units'])
ENGINEERING = {'org-product-eng', 'org-investing-team', 'org-trading-team', 'org-money-team', 'org-asset-team',
               'org-platform', 'org-data', 'org-security', 'org-ea'}
teams = []
for unit in units:
    if unit['id'] in ('org-bux', GROUP):
        continue
    headcount = rng.randint(6, 45)
    engineers = round(headcount * (rng.uniform(0.6, 0.9) if unit['id'] in ENGINEERING else rng.uniform(0.0, 0.1)))
    teams.append({'id': f'org/{unit["id"].removeprefix("org-")}', 'type': 'org-unit-headcount', 'icon': 'evidence-people.png',
                  'title': unit['name'], 'description': 'Aggregated head count; no individual records.',
                  'facts': [fact('headcount', 'head count', headcount, True), fact('engineers', 'engineers', engineers, True),
                            fact('contractorShare', 'contractor share', round(rng.uniform(0.0, 0.35), 2))],
                  'links': [], 'tags': ['people', 'aggregated'], 'subjects': [f'portfolio:{unit["id"]}']})
write('organization.json', 'synthetic: HR Suite head count, aggregated per organization unit', teams, {'units': len(teams)})
