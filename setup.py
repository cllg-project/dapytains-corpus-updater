from setuptools import setup, find_packages

setup(
    name="dapytains-corpus-updater",
    version="0.1.0",
    python_requires=">=3.11",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    install_requires=[
        "click>=8.0",
    ],
    entry_points={
        "console_scripts": [
            "corpus-updater=dapytains_corpus_updater.cli:main",
        ],
    },
)
