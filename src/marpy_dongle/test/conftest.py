import os
import sys

# Make `import marpy_dongle` and `import fake_dongle` work when running
# `pytest` straight from the package folder, without a colcon build.
_HERE = os.path.dirname(__file__)
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))
