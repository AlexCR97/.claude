# Python: critical

## UnsafeLoad: Untrusted data is never read with `pickle` or an unsafe YAML loader

`pickle.load`, `shelve`, and `yaml.load` with `Loader` or `UnsafeLoader` can run any code the data names while loading it. That includes a file in a shared folder or cache that someone else can write.

**Fix**: use JSON and validate the result, or `yaml.safe_load`.
