# Releasing the kit

1. Set `VERSION` (PEP 440: `1.0.0rc1`, `1.0.0`, `1.0.1`). The engine sends
   it in `hello`, and the worker refuses jobs whose `engine` differs (the
   platform repo's `contracts/queue.md`, worker loop step 4), so the
   coordinator's engine version must be the same string.
2. Rebuild the PDFs if their sources changed (needs the test extra's
   `typst`): `docs/bot-guide.pdf` from `dev/docs/bot-guide.typ`, and
   `docs/variant.pdf` from `dev/docs/problem-statement.typ` (the problem
   statement in the LaTeX look the organiser's partner made, rebuilt in
   Typst with the hand rankings added). `dev/docs/variant.typ` is the other
   Typst version, the one the rulebook checks read; keep the two in step.

   ```sh
   python -c "import typst; typst.compile('dev/docs/bot-guide.typ', output='docs/bot-guide.pdf'); typst.compile('dev/docs/problem-statement.typ', output='docs/variant.pdf')"
   ```

3. Run the release checks locally:

   ```sh
   PKB_FUZZ_MATCHES=10000 python -m pytest -q
   python -m build && python -m twine check --strict dist/*
   ```

4. Commit, then tag and push: `git tag v1.0.0-rc1 && git push origin v1.0.0-rc1`.
   `.github/workflows/release.yml` checks the tag against `VERSION`, runs
   the tests with the full fuzz, builds, and publishes: pre-releases (rc,
   beta, alpha, dev) to TestPyPI, final versions to PyPI.

One-time setup on each index (test.pypi.org, pypi.org): add a trusted
publisher for this repository, workflow `release.yml`, environment
`testpypi` or `pypi`; and create those two environments in the GitHub
repository settings.

Release candidates are for the platform (S2's worker image) and testers.
Install one with:

```sh
python -m pip install --pre -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ istc-pkbots-guillotine==1.0.0rc1
```

Participants get final versions only. Mid-event fixes: bump the patch
version, release, and tell participants to run `dealer update`, which pulls
a clone or prints the right pip command.
