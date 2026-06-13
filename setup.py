from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="actions-cost-saver",
    version="1.0.0",
    author="devgitdevdim",  # ← замени на свой GitHub username
    author_email="dow47181@gmail.com",
    description="Save up to 70% on GitHub Actions – audit your costs and optimize",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/devgitdevdim/actions-cost-saver",  # ← замени
    py_modules=["cost_saver"],
    install_requires=["requests>=2.28.0"],
    entry_points={
        "console_scripts": [
            "cost-saver=cost_saver:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.7",
)
