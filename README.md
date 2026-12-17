[![licence](https://img.shields.io/badge/license-MIT-green)](./LICENSE)
[![linting and testing](https://github.com/well-id/dliswriter/actions/workflows/LintAndTest.yml/badge.svg)](https://github.com/well-id/dliswriter/actions/workflows/LintAndTest.yml)
[![docs](https://readthedocs.com/projects/well-id-widcdliswriter/badge/?version=latest)](https://well-id-widcdliswriter.readthedocs-hosted.com/?badge=latest)
![pypi](https://img.shields.io/pypi/v/dliswriter)

# `dliswriter`

<p align="center" width="100%">
    <img width="15%" src="https://github.com/well-id/dliswriter/raw/master/src/dliswriter/logo.png">
</p>


Welcome to `dliswriter` - an open-source Python package for writing DLIS files.

The package allows you to specify the structure, data, and metadata of your DLIS file
in a simple and flexible fashion. A minimal example is shown below.

```python
import numpy as np  # for creating mock datasets
from dliswriter import DLISFile, enums

df = DLISFile()

lf = df.add_logical_file()  # a DLIS file is basically comprised of independent fully self-contained logical files

lf.add_origin("MY-ORIGIN")  # required; can contain metadata about the well, scan procedure, etc.

# define channels with numerical data and additional information
n_rows = 100  # all datasets must have the same number of rows
ch1 = lf.add_channel('DEPTH', data=np.linspace(0, 10, n_rows), units=enums.Unit.METER)
ch2 = lf.add_channel("RPM", data=np.arange(n_rows) % 10)
ch3 = lf.add_channel("AMPLITUDE", data=np.random.rand(n_rows, 5))

# define frame, referencing the above defined channels
main_frame = lf.add_frame("MAIN-FRAME", channels=(ch1, ch2, ch3), index_type=enums.FrameIndexType.BOREHOLE_DEPTH)

# write the data and metadata to a physical DLIS file
df.write('./new_dlis_file.DLIS')
```

For more details about the DLIS file format and using `dliswriter`, please see [the documentation](https://well-id-widcdliswriter.readthedocs-hosted.com/index.html).

### Performance
The numbers below were measured with `dliswriter` 1.3.0 writing `float64` data from memory to a local SSD,
with the default settings. Each figure is the median of 5 runs after a warm-up, and includes the file write itself.

| data | channels | file size | time | throughput |
|---|---|---|---|---|
| 400 000 rows, one 128-column image | 2 | 401 MiB | 0.68 s | 590 MiB/s |
| 100 000 rows, one 128-column image | 2 | 100 MiB | 0.18 s | 560 MiB/s |
| 1 000 000 rows, scalars only | 10 | 95 MiB | 0.18 s | 530 MiB/s |
| 1 000 000 rows, scalars only | 2 | 34 MiB | 0.08 s | 440 MiB/s |
| 25 000 rows, one 1000-column image | 2 | 191 MiB | 0.49 s | 390 MiB/s |
| 25 000 rows, ten 100-column images | 11 | 191 MiB | 0.50 s | 380 MiB/s |
| 25 000 rows, one hundred 10-column images | 101 | 191 MiB | 0.71 s | 270 MiB/s |

(AMD Ryzen 9 5900X, Windows 11, Python 3.13.13, numpy 2.5.4)

Memory use can be tuned with the `input_chunk_bytes` and `output_chunk_size` arguments of `DLISFile.write`
(see [this example](./examples/create_synth_dlis_variable_data.py)). Both default to bounded values which suit a wide 
range of data shapes, so they rarely need changing.

### Compatibility notes

Please note that some DLIS viewer applications are not fully compliant with the DLIS standard.
If a DLIS file produced by `dliswriter` causes issues in some of the viewers, it might not necessarily 
be a `dliswriter` bug.
Some of the known compatibility issues - and ways of dealing with them - are described 
[in a dedicated section of the documentation](https://well-id-widcdliswriter.readthedocs-hosted.com/userguide/compatibilityissues.html).
If you run into problems not covered by the documentation, please open a new [issue](https://github.com/well-id/dliswriter/issues).


## Installation
`dliswriter` can be installed from [PyPI](https://pypi.org/project/dliswriter/):

```commandline
pip install dliswriter
```

or [Anaconda](https://anaconda.org/conda-forge/dliswriter) (in a conda environment):
```commandline
conda install dliswriter -c conda-forge
```

### For developers
Setting up `dliswriter` for development purposes requires: 
- Python (at least 3.9)
- Anaconda, e.g. [Miniconda](https://docs.anaconda.com/free/miniconda/)
- [git](https://git-scm.com/)

Once these requirements are fulfilled, follow the steps below:

1. Clone the repository and enter it. From a console:
    ```commandline
    git clone https://github.com/well-id/dliswriter.git
    cd dliswriter
    ```

2. Create the `dlis-writer` environment from the [`environment.yaml`](./environment.yaml) file and activate it:
    ```commandline
    conda env create -f environment.yaml
    conda activate dlis-writer
    ```

3. Install `dliswriter` in editable mode using `pip`:
    ```commandline
    pip install --no-build-isolation --no-deps -e .
    ```
    For explanation of the required flags, see [this issue](https://github.com/conda/conda-build/issues/4251).

4. You're good to go! For verification, you can run the tests for the package 
(still from inside the `dliswriter` directory):
    ```commandline
    pytest .
    ```

## Contributing
To contribute to the `dliswriter`, please follow this procedure:
1. Fork the repository
2. Clone the fork to your computer
3. Check out the `devel` branch: `git checkout devel`
4. Create a new branch from `devel`: `git checkout -b <your branch name>`
5. Make your changes, commit them, and push them 
6. From the GitHub page of your fork, create a pull request to the original repository.

You can find some more detailed instructions about the fork-and-pull request workflow 
[in the GitHub Docs](https://docs.github.com/en/get-started/exploring-projects-on-github/contributing-to-a-project).

You might also want to have a look at our [issues log](https://github.com/well-id/dliswriter/issues).

---
## Authors
`dliswriter` has been developed at [Well ID](https://wellid.no/) by:

* [Dominika Dlugosz](https://github.com/the-mysh)
* [Magne Lauritzen](https://github.com/nup002)
* [Kamil Grunwald](https://github.com/Grundig)

With contributions from:
* [Tiago Brizolara](https://github.com/ltbrizolara)
* [Fernando Bordignon](https://github.com/fbordignon)


Based on the definition of the [RP66 v1 standard](https://energistics.org/sites/default/files/RP66/V1/Toc/main.html).
