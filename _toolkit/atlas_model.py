"""Load one organisation atlas: two published views, the links between them, and evidence.

An atlas lives in _config/atlases/<id>/:

  atlas.json       name, description and where the two views are published
  links.json       authored mappings between the product view and the portfolio view
  evidence/*.json  evidence fragments (Productscape fragment format plus `subjects`)

The two views are read, never written:

- the product view from a Productscape data project (source JSON of one domain);
- the portfolio view from an ea-factory site (the built docs/<group>/<id>/repository.js).

References are namespaced so links and evidence can point into either view:
  portfolio:<element-id>          an element of the EA architecture
  product:product/<id>            a Productscape product
  product:brick/<id>              a Productscape product brick
  product:data/<id>               a Productscape data asset
  product:customer/<id>           a Productscape customer
"""
import json
import os
from pathlib import Path

CONFIDENCE = ('high', 'medium', 'low')
MANAGEMENT_MODES = ('product', 'portfolio', 'saas')
PRODUCT_KINDS = ('product', 'brick', 'data', 'customer')
DEFAULT_RULES = {
    'activeCommits90d': 25,        # commits in 90 days that count as active development
    'lowLicenceUtilisation': 0.7,  # active users / seats below this is flagged
    'highP1Incidents90d': 3,       # P1 incidents in 90 days that mark an unhealthy application
    'costRisingPercent': 10,       # three-month cost growth flagged on retiring applications
}


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


# ---------------------------------------------------------------- product view (Productscape)

def walk_bricks(groups, path=()):
    for group in groups or []:
        name = group.get('name') or group.get('id') or ''
        for brick in group.get('bricks', []) or []:
            yield brick, path + (name,)
        yield from walk_bricks(group.get('subGroups', []) or [], path + (name,))


def walk_assets(groups):
    for group in groups or []:
        for asset in (group.get('dataAssets') or group.get('assets') or []):
            yield asset, group.get('name', '')
        yield from walk_assets(group.get('subGroups', []) or [])


def walk_channels(channels):
    for channel in channels or []:
        yield channel
        yield from walk_channels(channel.get('channels', []) or [])


def load_product_view(project_dir, domain):
    domain_dir = project_dir / '_config/product-domains' / domain
    if not domain_dir.is_dir():
        raise FileNotFoundError(f'Productscape domain not found: {domain_dir}')

    def load(relative, default):
        path = domain_dir / relative
        return read_json(path) if path.is_file() else default

    start = load('start/config.json', {})
    products = (load('product-deployments/products.json', {}).get('portfolio') or {}).get('products', []) or []
    product_bricks = {}
    for channel in walk_channels(load('product-deployments/deployment.json', {}).get('channels', [])):
        for deployed in channel.get('deployedBricks', []) or []:
            for use in deployed.get('usedInProducts', []) or []:
                product_bricks.setdefault(use.get('productId'), set()).add(deployed.get('brickId'))
    bricks = load('product-bricks/product-bricks.json', {})
    customers = load('customers/customers.json', [])
    assets = load('data/data-assets.json', {})
    return {
        'name': start.get('name') or domain_dir.name,
        'description': start.get('description', ''),
        'products': [{'id': p['id'], 'name': p.get('name', p['id']), 'group': p.get('type', ''),
                      'description': p.get('description', ''), 'page': f'product-deployments/landing_pages/{p["id"]}.html',
                      'brickIds': sorted(product_bricks.get(p['id'], ()))}
                     for p in products if p.get('id')],
        'bricks': [{'id': b['id'], 'name': b.get('name', b['id']), 'group': ' / '.join(path), 'status': b.get('status', ''),
                    'description': b.get('description', ''), 'page': f'product-bricks/landing_pages/{b["id"]}.html'}
                   for b, path in walk_bricks((bricks or {}).get('rootGroups', [])) if b.get('id')],
        'customers': [{'id': c['id'], 'name': c.get('name', c['id']), 'group': g.get('group', ''),
                       'page': f'customers/landing_pages/{c["id"]}.html'}
                      for g in customers or [] for c in g.get('customers', []) or [] if c.get('id')],
        'dataAssets': [{'id': a['id'], 'name': a.get('name', a['id']), 'group': group,
                        'page': f'product-bricks/data_pages/{a["id"]}.html'}
                       for a, group in walk_assets((assets or {}).get('rootGroups', [])) if a.get('id')],
    }


# ---------------------------------------------------------------- portfolio view (ea-factory)

PORTFOLIO_TYPES = ('capability', 'application', 'organization-unit', 'data-entity', 'stakeholder', 'technology', 'plateau')


def load_portfolio_view(site_dir):
    path = site_dir / 'repository.js'
    if not path.is_file():
        raise FileNotFoundError(f'EA site not built: {path} is missing (run eascapes.py build in the EA project)')
    text = path.read_text(encoding='utf-8')
    payload = json.loads(text.split('window.EA_REPOSITORY = ', 1)[1].rstrip().rstrip(';'))
    types = {t['id']: t for t in payload['metamodel']['elementTypes']}
    elements = {}
    for e in payload['elements']:
        if e['type'] not in PORTFOLIO_TYPES:
            continue
        props = {k: v for k, v in e['props'].items() if k in (
            'time', 'lifecycle', 'kind', 'vendor', 'criticality', 'businessFit', 'technicalFit', 'ownerId', 'capabilityIds',
            'technologyIds', 'retiredIn', 'introducedIn', 'costBand', 'hosting', 'standardStatus', 'importance',
            'maturity', 'targetMaturity', 'investment', 'category', 'date', 'kind')}
        elements[e['id']] = {'id': e['id'], 'type': e['type'], 'name': e['name'], 'group': e.get('group', ''),
                             'parent': e.get('parent'), 'props': props, 'page': f'elements/{e["id"]}.html'}
    architecture = payload['architecture']
    return {'name': architecture.get('name', ''), 'description': architecture.get('description', ''),
            'disclaimer': architecture.get('disclaimer', ''), 'organization': architecture.get('organization', {}),
            'typeNames': {t: types[t]['name'] for t in PORTFOLIO_TYPES if t in types},
            'elements': elements}


# ---------------------------------------------------------------- the atlas

class Atlas:
    def __init__(self, atlas_dir, docs_root):
        self.dir = Path(atlas_dir)
        self.id = self.dir.name
        self.docs_root = Path(docs_root)
        self.errors = []
        self.warnings = []
        self.config = {}
        self.product = None
        self.portfolio = None
        self.links = {}
        self.evidence = {'sources': [], 'fragments': []}
        self.sites = {}
        self.media = {}

    def error(self, where, message):
        self.errors.append(f'{where}: {message}')

    def warn(self, where, message):
        self.warnings.append(f'{where}: {message}')

    def load(self):
        try:
            self.config = read_json(self.dir / 'atlas.json')
        except (OSError, json.JSONDecodeError) as problem:
            self.error('atlas.json', str(problem))
            return self
        project_root = self.dir.parents[2]
        views = self.config.get('views', {})
        product, portfolio = views.get('product', {}), views.get('portfolio', {})
        product_project = (project_root / product.get('project', '')).resolve()
        portfolio_project = (project_root / portfolio.get('project', '')).resolve()
        atlas_docs = self.docs_root / self.id
        try:
            self.product = load_product_view(product_project, product.get('domain', ''))
            product_docs = product_project / 'docs' / product.get('domain', '')
            self.sites['product'] = os.path.relpath(product_docs, atlas_docs) + '/'
            self.media['product'] = product_docs / 'start/media/domain-overview.jpg'
            if not product_docs.is_dir():
                self.warn('atlas.json views.product', f'Productscape site not built at {product_docs}; links into it will not resolve')
        except FileNotFoundError as problem:
            self.error('atlas.json views.product', str(problem))
        try:
            portfolio_docs = portfolio_project / 'docs' / portfolio.get('architecture', '')
            self.portfolio = load_portfolio_view(portfolio_docs)
            self.sites['portfolio'] = os.path.relpath(portfolio_docs, atlas_docs) + '/'
            self.media['portfolio'] = portfolio_docs / 'media/overview.jpg'
        except (FileNotFoundError, ValueError, KeyError, IndexError) as problem:
            self.error('atlas.json views.portfolio', str(problem))
        if self.errors:
            return self
        self.load_links()
        self.load_evidence()
        return self

    # ---------- reference checks ----------

    def portfolio_ref(self, element_id, allowed, where):
        element = self.portfolio['elements'].get(element_id)
        if element is None:
            self.error(where, f'unknown portfolio element {element_id!r}')
        elif allowed and element['type'] not in allowed:
            self.error(where, f'{element_id!r} is a {element["type"]}; expected {" or ".join(allowed)}')

    def product_ref(self, kind, item_id, where):
        key = {'product': 'products', 'brick': 'bricks', 'data': 'dataAssets', 'customer': 'customers'}[kind]
        if item_id not in {item['id'] for item in self.product[key]}:
            self.error(where, f'unknown product-view {kind} {item_id!r}')

    def ids(self, item, field, allowed, where):
        values = item.get(field, []) or []
        if not isinstance(values, list):
            self.error(where, f'{field} must be a list of IDs')
            return
        for index, value in enumerate(values):
            self.portfolio_ref(value, allowed, f'{where}.{field}[{index}]')

    def subject(self, subject, where):
        if not isinstance(subject, str) or ':' not in subject:
            self.error(where, f'subject {subject!r} must be portfolio:<id> or product:<kind>/<id>')
            return
        namespace, value = subject.split(':', 1)
        if namespace == 'portfolio':
            self.portfolio_ref(value, None, where)
        elif namespace == 'product' and '/' in value and value.split('/', 1)[0] in PRODUCT_KINDS:
            self.product_ref(*value.split('/', 1), where)
        else:
            self.error(where, f'subject {subject!r} must be portfolio:<id> or product:<{"|".join(PRODUCT_KINDS)}>/<id>')

    # ---------- links ----------

    def load_links(self):
        path = self.dir / 'links.json'
        try:
            links = read_json(path)
        except (OSError, json.JSONDecodeError) as problem:
            self.error('links.json', str(problem))
            return
        for i, item in enumerate(links.get('brickLinks', []) or []):
            where = f'links.json brickLinks[{i}]'
            self.product_ref('brick', item.get('brickId'), where + '.brickId')
            self.ids(item, 'capabilityIds', ('capability',), where)
            self.ids(item, 'applicationIds', ('application',), where)
            if item.get('confidence', 'high') not in CONFIDENCE:
                self.error(where, f'confidence must be one of {CONFIDENCE}')
        for i, item in enumerate(links.get('productLinks', []) or []):
            where = f'links.json productLinks[{i}]'
            self.product_ref('product', item.get('productId'), where + '.productId')
            self.ids(item, 'applicationIds', ('application',), where)
            if item.get('ownerId'):
                self.portfolio_ref(item['ownerId'], ('organization-unit',), where + '.ownerId')
            if item.get('managementMode', 'product') not in MANAGEMENT_MODES:
                self.error(where, f'managementMode must be one of {MANAGEMENT_MODES}')
        for i, item in enumerate(links.get('dataLinks', []) or []):
            where = f'links.json dataLinks[{i}]'
            self.product_ref('data', item.get('dataAssetId'), where + '.dataAssetId')
            self.ids(item, 'dataEntityIds', ('data-entity',), where)
        for i, item in enumerate(links.get('customerLinks', []) or []):
            where = f'links.json customerLinks[{i}]'
            self.product_ref('customer', item.get('customerId'), where + '.customerId')
            self.ids(item, 'stakeholderIds', ('stakeholder',), where)
        linked = {item.get('brickId') for item in links.get('brickLinks', []) or []}
        for brick in self.product['bricks']:
            if brick['id'] not in linked:
                self.warn('links.json', f'product brick {brick["id"]!r} is not linked to the portfolio view')
        self.links = {key: links.get(key, []) or [] for key in ('brickLinks', 'productLinks', 'dataLinks', 'customerLinks')}
        self.rules = dict(DEFAULT_RULES, **(links.get('rules') or {}))

    # ---------- evidence ----------

    def load_evidence(self):
        seen = set()
        for path in sorted((self.dir / 'evidence').glob('*.json')):
            where_file = f'evidence/{path.name}'
            try:
                data = read_json(path)
            except json.JSONDecodeError as problem:
                self.error(where_file, f'invalid JSON: {problem}')
                continue
            self.evidence['sources'].append({'file': path.name, **(data.get('config') or {})})
            for i, fragment in enumerate(data.get('fragments', []) or []):
                where = f'{where_file} fragments[{i}]'
                if not isinstance(fragment, dict) or not fragment.get('id'):
                    self.error(where, 'a fragment needs an id')
                    continue
                if fragment['id'] in seen:
                    self.error(where, f'duplicate fragment id {fragment["id"]!r}')
                    continue
                seen.add(fragment['id'])
                for j, subject in enumerate(fragment.get('subjects', []) or []):
                    self.subject(subject, f'{where}.subjects[{j}]')
                self.evidence['fragments'].append(dict(fragment, source=path.name))

    # ---------- output ----------

    def payload(self):
        return {'atlas': {'id': self.id, **{k: v for k, v in self.config.items() if k != 'views'}},
                'sites': self.sites, 'product': self.product, 'portfolio': self.portfolio, 'links': self.links,
                'rules': self.rules, 'evidence': self.evidence, 'reconciliation': reconcile(self)}


def load_atlas(atlas_dir, docs_root):
    return Atlas(atlas_dir, docs_root).load()


# ---------------------------------------------------------------- reconciliation

def fact_values(fragment):
    return {f.get('key'): f.get('value') for f in fragment.get('facts', []) or [] if f.get('key')}


def monthly_cost(facts):
    if isinstance(facts.get('monthlyCost'), (int, float)):
        return facts['monthlyCost']
    if isinstance(facts.get('annualCost'), (int, float)):
        return facts['annualCost'] / 12
    return 0


def reconcile(atlas):
    """Observed facts per application, coverage, orphans, and findings where a view's claim
    and the evidence (or the two views) disagree. Each finding is a question for an owner."""
    rules, elements = atlas.rules, atlas.portfolio['elements']
    name = lambda element_id: elements[element_id]['name'] if element_id in elements else element_id
    apps = [e for e in elements if elements[e]['type'] == 'application']
    observed = {app: {'monthlyCost': 0, 'commits90d': 0, 'repos': 0, 'p1Incidents90d': 0, 'seats': 0,
                      'activeUsers90d': 0, 'fragments': [], 'teams': []} for app in apps}
    coverage = {'cost': {'mapped': 0, 'total': 0}, 'commits': {'mapped': 0, 'total': 0}, 'fragments': {'mapped': 0, 'total': 0}}
    orphans, findings = [], []

    def finding(kind, severity, subject, title, detail, evidence=()):
        findings.append({'kind': kind, 'severity': severity, 'subject': subject, 'title': title, 'detail': detail,
                         'evidence': list(evidence)})

    for fragment in atlas.evidence['fragments']:
        facts = fact_values(fragment)
        subjects = [s.split(':', 1)[1] for s in fragment.get('subjects', []) or [] if s.startswith('portfolio:')]
        app_subjects = [s for s in subjects if s in observed]
        cost = monthly_cost(facts)
        commits = facts.get('commits90d') if isinstance(facts.get('commits90d'), int) else 0
        coverage['cost']['total'] += cost
        coverage['commits']['total'] += commits
        coverage['fragments']['total'] += 1
        if fragment.get('subjects'):
            coverage['fragments']['mapped'] += 1
        else:
            orphans.append({'id': fragment['id'], 'type': fragment.get('type', ''), 'title': fragment.get('title', ''),
                            'source': fragment['source'], 'monthlyCost': round(cost), 'commits90d': commits})
        if app_subjects:
            coverage['cost']['mapped'] += cost
            coverage['commits']['mapped'] += commits
        for app in app_subjects:
            props, o = elements[app]['props'], observed[app]
            o['fragments'].append(fragment['id'])
            o['monthlyCost'] += cost / len(app_subjects)
            o['commits90d'] += commits
            for key in ('p1Incidents90d', 'seats', 'activeUsers90d'):
                o[key] += facts.get(key, 0) or 0
            if fragment.get('type') == 'source-code-repository':
                o['repos'] += 1
                team = facts.get('team')
                if team and team not in o['teams']:
                    o['teams'].append(team)
                if team and props.get('ownerId') and team != props['ownerId']:
                    finding('ownership', 'medium', 'portfolio:' + app, f'{fragment.get("title")} is built by another unit',
                            f'The portfolio view says {name(props["ownerId"])} owns {name(app)}; '
                            f'the commits come from {name(team)}.', [fragment['id']])
                for tech_id in subjects:
                    tech = elements.get(tech_id)
                    status = tech and tech['props'].get('standardStatus')
                    if tech and tech['type'] == 'technology' and status in ('containment', 'retired') \
                            and commits >= rules['activeCommits90d']:
                        finding('standards', 'medium', 'portfolio:' + app, f'Active development on {status} technology',
                                f'{fragment.get("title")} had {commits} commits in 90 days on {tech["name"]}, '
                                f'a {status} standard.', [fragment['id']])
            if fragment.get('type') == 'aws-account-cost':
                hosting = {elements[t]['props'].get('hosting') for t in props.get('technologyIds', []) or [] if t in elements}
                if 'public-cloud' not in hosting:
                    finding('hosting', 'medium', 'portfolio:' + app, 'Public-cloud spend on an application modelled off the cloud',
                            f'{fragment.get("title")} costs about EUR {cost:,.0f} a month, but no public-cloud technology '
                            f'is modelled for {name(app)}.', [fragment['id']])
            trend = facts.get('costTrend3m')
            if isinstance(trend, (int, float)) and trend > rules['costRisingPercent'] and props.get('time') in ('eliminate', 'migrate'):
                finding('cost', 'high', 'portfolio:' + app, f'Cost rising on an application marked {props["time"]}',
                        f'{fragment.get("title")} grew {trend}% in three months.', [fragment['id']])

    for app in apps:
        props, o = elements[app]['props'], observed[app]
        o['monthlyCost'] = round(o['monthlyCost'])
        if props.get('lifecycle') not in ('planned', 'retired') and not o['fragments']:
            finding('footprint', 'low', 'portfolio:' + app, 'No observed footprint',
                    'No cost, code, licence or incident evidence points at this application; '
                    'it may be missing from the evidence, or no longer exist.')
        retiring = props.get('time') == 'eliminate' or (props.get('retiredIn') and props.get('lifecycle') == 'phasing-out')
        if retiring and o['commits90d'] >= rules['activeCommits90d']:
            finding('lifecycle', 'high', 'portfolio:' + app, 'Active development on a retiring application',
                    f'{o["commits90d"]} commits in 90 days, while the portfolio view marks it {props.get("time")} '
                    f'(retires in {name(props.get("retiredIn", "?"))}).', o['fragments'])
        if o['p1Incidents90d'] >= rules['highP1Incidents90d']:
            finding('health', 'high' if props.get('time') == 'invest' else 'medium', 'portfolio:' + app, 'Unhealthy application',
                    f'{o["p1Incidents90d"]} P1 incidents in 90 days; rated {props.get("time")} '
                    f'with technical fit {props.get("technicalFit", "?")}/5.', o['fragments'])
        if o['seats'] and o['activeUsers90d'] / o['seats'] < rules['lowLicenceUtilisation']:
            finding('licence', 'low', 'portfolio:' + app, 'Low licence utilisation',
                    f'{o["activeUsers90d"]:,} of {o["seats"]:,} seats active in 90 days '
                    f'({o["activeUsers90d"] / o["seats"]:.0%}).', o['fragments'])

    # The two views against each other; no evidence needed.
    bricks = {b['id']: b for b in atlas.product['bricks']}
    for link in atlas.links['brickLinks']:
        brick = bricks.get(link.get('brickId'))
        if not brick:
            continue
        live = [a for a in link.get('applicationIds', []) if a in elements and elements[a]['props'].get('lifecycle') != 'retired']
        if brick.get('status') == 'invest' and live and all(elements[a]['props'].get('time') in ('tolerate', 'eliminate') for a in live):
            finding('alignment', 'high', 'product:brick/' + brick['id'], 'Product invests, portfolio does not',
                    f'The product view marks {brick["name"]} invest; every application behind it is rated tolerate or eliminate.')
        retiring = [a for a in live if elements[a]['props'].get('time') == 'eliminate']
        if retiring:
            finding('alignment', 'medium', 'product:brick/' + brick['id'], 'Brick runs partly on systems being eliminated',
                    f'{brick["name"]} depends on {", ".join(name(a) for a in retiring)}; '
                    'the product roadmap has to absorb the migration.')
        if link.get('confidence') == 'low':
            finding('mapping', 'low', 'product:brick/' + brick['id'], 'Low-confidence link',
                    link.get('note') or 'The link between this brick and the portfolio needs review.')

    rank = {'high': 0, 'medium': 1, 'low': 2}
    findings.sort(key=lambda f: (rank[f['severity']], f['kind'], f['subject']))
    for item in coverage.values():
        item['mapped'], item['total'] = round(item['mapped']), round(item['total'])
    orphans.sort(key=lambda o: -(o['monthlyCost'] or 0))
    return {'observed': {k: v for k, v in observed.items() if v['fragments']}, 'coverage': coverage,
            'orphans': orphans, 'findings': findings}
