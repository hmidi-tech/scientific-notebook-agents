

recover_notebook = recover  # noqa: F821


def recover(inputs):
    import base64
    import os
    import re
    from pathlib import Path

    cache = Path("/tmp/seaborn-data")
    cache.mkdir(exist_ok=True)
    os.environ["SEABORN_DATA"] = str(cache)
    for filename, contents in inputs["files"].items():
        if not re.fullmatch(r"[a-z_]+\.csv", filename):
            raise ValueError("Unexpected example dataset path")
        (cache / filename).write_bytes(base64.b64decode(contents, validate=True))
    return recover_notebook(inputs)
