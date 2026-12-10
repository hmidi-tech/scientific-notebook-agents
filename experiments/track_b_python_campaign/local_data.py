

recover_after_data = recover  # noqa: F821


def recover(inputs):
    import base64
    import re
    from pathlib import Path

    Path("/tmp/plots").mkdir(exist_ok=True)
    for name, payload in inputs["local_data"].items():
        if (name not in {
                    "data/air_temperature.nc", "data/rasm.nc", "data/clusterable_data.npy",
                    "data/folium/us-states.json",
                    "data/bmc/3dPendulum.txt", "data/bmc/postureData.txt",
                    "data/widgets/WidgetArch.png",
                }
                and not re.fullmatch(r"data/(?:[\w-]+/)*[\w.-]+\.csv", name, flags=re.ASCII)
                and not re.fullmatch(
                    r"data/pv_ice/SupportingMaterial/[\w.-]+\.xlsx", name, flags=re.ASCII
                )):
            raise ValueError("Unexpected local data path")
        destination = Path("/tmp") / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(base64.b64decode(payload, validate=True))
    return recover_after_data(inputs)
