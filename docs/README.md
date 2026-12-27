# The guide

`it/` and `en/` hold the same pages in two languages: change both. They become <https://gcerretani.github.io/antenati/> with [Zensical](https://zensical.org/):

```text
pip install -r requirements/docs.txt
zensical serve -f zensical.it.toml          # to look at one language while writing
zensical build --strict -f zensical.it.toml # into site/it, as the workflow does
```

`index.html` sends each reader to their language. The pictures show an invented register: images of the portal must not be published here.

[architecture.md](architecture.md) is about the code, and stays out of the site.
