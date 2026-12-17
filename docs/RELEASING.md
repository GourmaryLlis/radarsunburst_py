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

1. Inspect the four gallery images and standalone HTML in a browser. Check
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
5. Configure a GitHub Trusted Publisher separately on
   [TestPyPI](https://test.pypi.org/manage/account/publishing/) and
   [PyPI](https://pypi.org/manage/account/publishing/). Use project
   `radarsunburst`, owner `GourmaryLlis`, repository `radarsunburst_py`,
   workflow `publish.yml` and environment `testpypi` or `pypi` respectively.
   Restrict both GitHub environments to the main branch. Never commit tokens.
6. In [Publish distributions](https://github.com/GourmaryLlis/radarsunburst_py/actions/workflows/publish.yml),
   run `check` on main to build and test without publishing. Review the
   artifact, checksums and cross-platform tests for the same commit.
7. With release approval, select `testpypi` for a public trial. In a clean
   environment install dependencies from PyPI, then install the test wheel
   with `python -m pip install --index-url https://test.pypi.org/simple/ --no-deps --only-binary=:all: radarsunburst==0.1.1`.
   Confirm the version, import and gallery before selecting `pypi` for the
   production release. Each dispatch builds and tests its own distributions.
   Verify the final installation from PyPI in a fresh environment.
