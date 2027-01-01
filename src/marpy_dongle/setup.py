from glob import glob

from setuptools import find_packages, setup

package_name = "marpy_dongle"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools", "pyserial"],
    extras_require={"test": ["pytest"]},
    zip_safe=True,
    maintainer="Tamir Levin",
    maintainer_email="tamirlvn@gmail.com",
    description="ROS 2 bridge for the MARPY USB dongle",
    license="MIT",
    entry_points={
        "console_scripts": [
            "bridge = marpy_dongle.bridge_node:main",
            "find_dongle = marpy_dongle.serial_link:main",
            "pair = marpy_dongle.pair:main",
        ],
    },
)
