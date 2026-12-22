# Organisation atlas project

This project holds organisation atlases. An atlas joins a product view (a Productscape
domain) and a portfolio view (an ea-factory architecture), adds links between them and
evidence, and generates `docs/<atlas>/`.

The two views are read, never written:
- Edit products and bricks in `productscape-examples`.
- Edit capabilities and applications in `ea-examples`.
- Rebuild the EA site before the atlas. The atlas reads its `repository.js`.

Edit only these files:
- `_config/atlases/<id>/atlas.json`
- `_config/atlases/<id>/links.json`
- `_config/atlases/<id>/evidence/*.json`

`docs/` is generated.

Use namespaced references in links and evidence:
- `portfolio:<id>` for an element of the EA architecture;
- `product:<product|brick|data|customer>/<id>` for an item of the Productscape domain.

Keep people data aggregated to organization units.

All evidence is synthetic. Regenerate it with the atlas's generator in
`tools/synthetic-evidence/` (`generate_odido_evidence.py`, `generate_bux_evidence.py`);
never present it as real.

The code in `_toolkit/` uses the Python standard library only:
- `atlas_model.py` loads an atlas and runs the checks.
- `templates/` holds the page templates. `frame.html` renders both `product/` and `portfolio/`: the atlas nav over the sibling site in an iframe.
- Generated pages must work as static HTML.

After changes, run:

```sh
python3 orgatlas.py validate --all --strict
python3 orgatlas.py build --all
```

Then load the five pages (home, product, portfolio, links, evidence) in a headless browser and check them for script errors.
