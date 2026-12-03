

import zipfile
import tempfile
from pathlib import Path
import OpenEXR
import numpy as np

with zipfile.ZipFile("visionsim_dataset.zip") as z:

    files = sorted(
        name for name in z.namelist()
        if name.startswith("flows/")
        and name.endswith(".exr")
    )

    print("Total frames:", len(files))
    print()

    with tempfile.TemporaryDirectory() as folder:

        path = Path(folder) / "flow.exr"

        for i, name in enumerate(files):

            path.write_bytes(z.read(name))

            with OpenEXR.File(
                str(path), separate_channels=True
            ) as exr:

                channels = exr.channels()

                r = channels["R"].pixels
                g = channels["G"].pixels
                b = channels["B"].pixels
                a = channels["A"].pixels

                rg = np.sqrt(r**2 + g**2)
                ba = np.sqrt(b**2 + a**2)

                print(
                    f"Frame {i+1:02d} | "
                    f"RG mean: {np.nanmean(rg):.6f} | "
                    f"BA mean: {np.nanmean(ba):.6f}"
                )
