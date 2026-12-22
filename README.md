# Organisation atlas examples

An organisation atlas shows one organisation through four views:

| View | Centred on | Where it comes from |
| --- | --- | --- |
| **Product view** | customers, products and the product bricks they are built from | a Productscape domain (`productscape-examples`) |
| **Portfolio view** | capabilities, the application portfolio, standards, roadmap and governance | an ea-factory architecture (`ea-examples`) |
| **Links** | how products and bricks map onto capabilities and applications, data assets onto data entities, customers onto stakeholders | authored here, in `links.json` |
| **Evidence** | what is observed (cost, code activity, incidents, licences, head count), and where it contradicts either view | collected outside, stored here in `evidence/` |

The product and portfolio views stay independent: each has its own project, toolkit and
site, and neither knows about the atlas. The atlas only reads what they publish, adds the
links and the evidence, and generates one home page plus a page per view. All pages share
the atlas nav at the top. The Product and Portfolio pages (`product/`, `portfolio/`) show the
sibling site underneath that nav in a frame, and the hash names the site page, for example
`portfolio/index.html#elements/app-tmo-bss.html`. Chips on the Links and Evidence pages
link through those frame pages, and "Open on its own" leaves the atlas.

| Atlas | Description |
| --- | --- |
| [Odido](_config/atlases/odido/atlas.json) | The illustrative Odido product view and portfolio view, linked, with synthetic evidence |
| [BUX](_config/atlases/bux/atlas.json) | The illustrative BUX product view and portfolio view (a neobroker moving onto ABN AMRO group platforms), linked, with synthetic evidence |

## Build

Put the three projects next to each other and build the two views first:

```text
workspace/
  productscape-examples/   python3 productscapes.py build ...   (product view)
  ea-examples/             python3 eascapes.py build odido      (portfolio view)
  org-atlas-examples/
```

```sh
python3 orgatlas.py list
python3 orgatlas.py validate --all --strict
python3 orgatlas.py build --all
python3 -m http.server 8000 --directory ..
```

Then open <http://localhost:8000/org-atlas-examples/docs/>. Serve the workspace root, not
`docs/`, because the atlas shows the two sibling sites. Over `file://` the frames still
load, but the address bar cannot follow navigation inside them. The scripts use the Python
standard library only.

## An atlas

```text
_config/atlases/<id>/
  atlas.json        name, description, disclaimer, and where the two views are published
  links.json        brickLinks, productLinks, dataLinks, customerLinks, rules
  evidence/*.json   evidence files
```

`atlas.json` names the views. `project` is relative to this project. `domain` is the
Productscape domain path; `architecture` is the `<group>/<id>` of the EA site:

```json
"views": {
  "product":   {"project": "../productscape-examples", "domain": "other/odido"},
  "portfolio": {"project": "../ea-examples", "architecture": "telecom/odido"}
}
```

The product view is read from the Productscape domain's source JSON: products, the
bricks that products are deployed with, customers and data assets. The portfolio view is
read from the built EA site's `repository.js`, the published contract of an ea-factory
site.

**Links** carry a `confidence` (`high`, `medium` or `low`) and an optional `note`. Product
links also carry the owning organization unit and a `managementMode` (`product`,
`portfolio` or `saas`):

```json
{"brickId": "bill", "capabilityIds": ["cap-invoicing", "cap-payments"],
 "applicationIds": ["app-billing", "app-payments"], "confidence": "medium",
 "note": "The Tele2 base is billed from Tele2 BSS until Transition 1."}
```

**Evidence** uses the Productscape evidence fragment format
(`{config, fragments: [{id, type, title, description, facts, links, tags}]}`), with
two additions:

- `subjects` says what a fragment is about. Each subject is `portfolio:<element-id>` or
  `product:<product|brick|data|customer>/<id>`.
- Facts can have a `key`. The checks read `monthlyCost`, `annualCost`, `costTrend3m`,
  `commits90d`, `team`, `p1Incidents90d`, `seats`, `activeUsers90d` and `headcount`.

Keep people data aggregated to organization units. Do not store records about
individual people.

## Checks

The Evidence page runs these rules. Thresholds are in `links.json` under `rules`.

| Check | Fires when |
| --- | --- |
| Retiring yet actively developed | An application marked eliminate (or phasing out with a retirement plateau) has many commits |
| Cost rising on retiring systems | Cost grows on an application marked eliminate or migrate |
| Development on containment standards | A repository is active on containment or retired technology |
| Hosting differs from the model | There is public-cloud spend on an application with no public-cloud technology modelled |
| Built by another unit | The committing team is not the owner on record |
| Unhealthy applications | An application has frequent P1 incidents |
| Low licence utilisation | Active users are a small share of licensed seats |
| No observed footprint | A live application has no evidence at all |
| Product and portfolio views disagree | A brick the product view invests in runs only on tolerate or eliminate applications, or runs partly on applications being eliminated |
| Links to review | A link has low confidence |

Records that point at nothing are listed as unmapped.

## Validation

`validate` reports these as errors:

- unknown products, bricks, data assets or customers;
- unknown portfolio elements, or elements of the wrong type;
- malformed subjects;
- duplicate evidence IDs.

It reports a product brick with no link as a warning. `--strict` treats warnings as
errors.

## The evidence is synthetic

Each atlas has its own generator in `tools/synthetic-evidence/`:
`generate_odido_evidence.py` and `generate_bux_evidence.py`. Each generator:

- reads the portfolio view's sources from `../ea-examples` and the links from
  `links.json`.
- uses a fixed seed, so it produces the same numbers on every run.
- plants a few contradictions on purpose, so every check has an example.

Rerun the generator after changing that organisation's applications or links. Every number it produces is
invented.
