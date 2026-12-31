"""Report missing or changed personal files without writing anything."""
from install import main

if __name__ == "__main__":
    raise SystemExit(main(verify=True))
