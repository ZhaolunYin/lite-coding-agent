"""Plugin loading: imports the extensions named in [plugins] files.

A plugin is a .py file in the plugin directory that defines `setup()`. lite
imports it and calls setup(), which registers tools and commands through
lite.tools.register / lite.commands.register. A plugin that fails to import or
set up is reported and skipped, so one bad file cannot stop the agent.
"""
import importlib.util
import os
import sys

from .config import FORMAT_ERROR, PLUGIN_FILES, plugin_dir


def load_plugins():
    """Load the plugins listed in the config; call once, before the first request."""
    os.makedirs(plugin_dir, exist_ok=True)      # created even when no plugins are listed
    for filename in PLUGIN_FILES:
        _load(filename)


def _load(filename):
    if not filename.endswith(".py"):
        print(FORMAT_ERROR(f"[plugin {filename}: expected a .py filename]"))
        return

    path = os.path.join(plugin_dir, filename)
    key = "lite_plugin_" + filename[:-3]
    try:
        spec = importlib.util.spec_from_file_location(key, path)
        if spec is None or spec.loader is None:
            raise TypeError
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module          # must be in place before exec_module
        spec.loader.exec_module(module)
        # setup() is the plugin's own function -- lite only looks up the name.
        # It is called with no arguments and its return value is ignored, so a
        # plugin that needs context reads the config itself.
        setup = getattr(module, "setup", None)
    except Exception as e:
        sys.modules.pop(key, None)
        print(FORMAT_ERROR(f"[plugin {filename}: import failed: {e}]"))
        return

    if not callable(setup):
        print(FORMAT_ERROR(f"[plugin {filename}: no setup()]"))
        return
    # A separate try from the import above, so the message says which phase failed.
    try:
        setup()
    except Exception as e:
        sys.modules.pop(key, None)
        print(FORMAT_ERROR(f"[plugin {filename}: setup failed: {e}]"))
