"""运行时桩：mediapipe 的 drawing_utils 顶层 import matplotlib，但我们从不使用绘图功能。

打包时排除 matplotlib（省 ~70MB），在媒体管道导入前注入轻量替身，避免 ModuleNotFoundError。
"""
import sys
import types

if "matplotlib" not in sys.modules:
    mpl = types.ModuleType("matplotlib")
    mpl.__version__ = "0.0-stub"

    pyplot = types.ModuleType("matplotlib.pyplot")

    collections = types.ModuleType("matplotlib.collections")

    class _Collection:
        def __init__(self, *args, **kwargs):
            pass

        def set_array(self, *args, **kwargs):
            pass

        def set_linewidth(self, *args, **kwargs):
            pass

        def set_color(self, *args, **kwargs):
            pass

    collections.LineCollection = _Collection
    collections.PathCollection = _Collection
    collections.PatchCollection = _Collection

    mpl.pyplot = pyplot
    mpl.collections = collections
    sys.modules["matplotlib"] = mpl
    sys.modules["matplotlib.pyplot"] = pyplot
    sys.modules["matplotlib.collections"] = collections
