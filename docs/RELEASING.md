# Release checklist

Work in a fresh environment at the repository root. R is optional. Only
maintainers refreshing the numerical fixtures need R radarsunburst 0.7.1,
ggplot2 and jsonlite. Run `Rscript --vanilla tests/reference.R` and review
the fixture and theme changes if refreshing them.

```bash
python -m pip install -e ".[test]" build twine ruff
python -m pytest -q
ruff check src examples tests
python examples/gallery.py --html
python -m build
python -m twine check --strict dist/*
```

1. Inspect the three gallery images and standalone HTML in a browser. Check
   hover, series visibility, label positions and legend keys on different screens.
2. Review code, credits and distribution rights for the data and gallery.
   Read [data provenance](DATA.md). Confirm the intended distribution name,
   version, author, license and GitHub URLs.
3. Build from a clean checkout. Use a new empty environment to install the
   wheel, then run static examples without Plotly. Test the interactive extra
   and check that all four CSVs and theme presets are present. Inspect the
   sdist and compare the artifact hashes with those tested.
4. Review the [packaging guide](https://packaging.python.org/en/latest/tutorials/packaging-projects/).
   TestPyPI and PyPI are separate services. Check availability at upload
   time. No name is reserved by this repository.
5. The GitHub workflow tests only. After maintainer approval, upload only
   the verified wheel and source archive. Consider
   [Trusted Publishing](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
   for a separate release workflow. Never commit tokens. Verify installation
   from the target index after publication.

This repository contains the Python implementation and current reference
outputs. It does not require the R source tree or any prior release archives.
