"""
Plugin Loader

Dynamically loads and manages plugins with error isolation.
"""

import os
import sys
import importlib.util
import traceback
from typing import Dict, Optional, List
from .base_plugin import BasePlugin, PluginManifest


class PluginLoader:
    """
    Manages plugin loading, unloading, and lifecycle.

    Implements error isolation (PL2) to ensure plugin failures don't crash the system.
    """

    def __init__(self, plugins_dir: str, manifest_path: str):
        """
        Initialize plugin loader.

        Args:
            plugins_dir: Directory where plugin files are stored
            manifest_path: Path to plugin_manifest.json
        """
        self.plugins_dir = plugins_dir
        self.manifest = PluginManifest(manifest_path)
        self.loaded_plugins: Dict[str, BasePlugin] = {}

        # Create plugins directory if it doesn't exist
        os.makedirs(plugins_dir, exist_ok=True)

    def discover_plugins(self) -> List[str]:
        """
        Discover available plugin files in the plugins directory.

        Returns:
            List of plugin file names
        """
        try:
            plugins = []
            for filename in os.listdir(self.plugins_dir):
                if filename.endswith('.py') and not filename.startswith('__'):
                    plugins.append(filename)
            return plugins
        except Exception as e:
            print(f"[Plugin] Error discovering plugins: {e}")
            return []

    def load_plugin(self, plugin_id: str, plugin_file: str) -> bool:
        """
        Load a plugin from file with error isolation.

        Args:
            plugin_id: Unique identifier for the plugin
            plugin_file: Python file name (e.g., 'room_chat.py')

        Returns:
            True if loaded successfully, False otherwise
        """
        try:
            # Check if already loaded
            if plugin_id in self.loaded_plugins:
                print(f"[Plugin] {plugin_id} is already loaded")
                return True

            # Construct full path
            plugin_path = os.path.join(self.plugins_dir, plugin_file)

            if not os.path.exists(plugin_path):
                print(f"[Plugin] Plugin file not found: {plugin_path}")
                return False

            # Dynamically load the module
            spec = importlib.util.spec_from_file_location(plugin_id, plugin_path)
            if spec is None or spec.loader is None:
                print(f"[Plugin] Failed to load spec for {plugin_id}")
                return False

            module = importlib.util.module_from_spec(spec)
            sys.modules[plugin_id] = module
            spec.loader.exec_module(module)

            # Find the plugin class (should inherit from BasePlugin)
            plugin_class = None
            for item_name in dir(module):
                item = getattr(module, item_name)
                if (isinstance(item, type) and
                    issubclass(item, BasePlugin) and
                    item is not BasePlugin):
                    plugin_class = item
                    break

            if plugin_class is None:
                print(f"[Plugin] No BasePlugin subclass found in {plugin_file}")
                return False

            # Get plugin info from manifest or use defaults
            plugin_info = self.manifest.get_plugin(plugin_id)
            if plugin_info is None:
                plugin_info = {
                    'id': plugin_id,
                    'name': plugin_id,
                    'description': 'No description',
                    'version': '1.0.0',
                    'min_core_version': '1.0.0'
                }

            # Instantiate plugin
            plugin_instance = plugin_class(plugin_info)

            # Call lifecycle method
            if not plugin_instance.on_load():
                print(f"[Plugin] {plugin_id} on_load() returned False")
                return False

            plugin_instance.enabled = True
            self.loaded_plugins[plugin_id] = plugin_instance

            # Update manifest
            plugin_info['enabled'] = True
            self.manifest.add_plugin(plugin_id, plugin_info)

            print(f"[Plugin] Successfully loaded: {plugin_instance.name}")
            return True

        except Exception as e:
            # Error isolation: catch all errors to prevent system crash
            print(f"[Plugin] Error loading {plugin_id}: {e}")
            traceback.print_exc()
            return False

    def unload_plugin(self, plugin_id: str) -> bool:
        """
        Unload a plugin with error isolation.

        Args:
            plugin_id: ID of plugin to unload

        Returns:
            True if unloaded successfully, False otherwise
        """
        try:
            if plugin_id not in self.loaded_plugins:
                print(f"[Plugin] {plugin_id} is not loaded")
                return False

            plugin = self.loaded_plugins[plugin_id]

            # Call lifecycle method
            if not plugin.on_unload():
                print(f"[Plugin] {plugin_id} on_unload() returned False")
                return False

            plugin.enabled = False
            del self.loaded_plugins[plugin_id]

            # Update manifest
            plugin_info = self.manifest.get_plugin(plugin_id)
            if plugin_info:
                plugin_info['enabled'] = False
                self.manifest.add_plugin(plugin_id, plugin_info)

            print(f"[Plugin] Successfully unloaded: {plugin.name}")
            return True

        except Exception as e:
            # Error isolation
            print(f"[Plugin] Error unloading {plugin_id}: {e}")
            traceback.print_exc()
            return False

    def install_plugin(self, plugin_file: str, plugin_info: Dict) -> bool:
        """
        Install a new plugin.

        Args:
            plugin_file: Plugin file name
            plugin_info: Plugin metadata

        Returns:
            True if installed successfully
        """
        try:
            plugin_id = plugin_info['id']

            # Add to manifest
            self.manifest.add_plugin(plugin_id, plugin_info)

            # Load the plugin
            return self.load_plugin(plugin_id, plugin_file)

        except Exception as e:
            print(f"[Plugin] Error installing plugin: {e}")
            return False

    def uninstall_plugin(self, plugin_id: str) -> bool:
        """
        Uninstall a plugin completely.

        Args:
            plugin_id: ID of plugin to uninstall

        Returns:
            True if uninstalled successfully
        """
        try:
            # Unload if loaded
            if plugin_id in self.loaded_plugins:
                plugin = self.loaded_plugins[plugin_id]
                plugin.on_uninstall()
                self.unload_plugin(plugin_id)

            # Remove from manifest
            self.manifest.remove_plugin(plugin_id)

            print(f"[Plugin] Successfully uninstalled: {plugin_id}")
            return True

        except Exception as e:
            print(f"[Plugin] Error uninstalling {plugin_id}: {e}")
            return False

    def get_plugin(self, plugin_id: str) -> Optional[BasePlugin]:
        """Get a loaded plugin instance."""
        return self.loaded_plugins.get(plugin_id)

    def list_loaded_plugins(self) -> List[BasePlugin]:
        """Get list of all loaded plugins."""
        return list(self.loaded_plugins.values())

    def load_all_enabled(self):
        """Load all plugins marked as enabled in manifest."""
        for plugin_id, plugin_info in self.manifest.list_plugins().items():
            if plugin_info.get('enabled', False):
                # Try to find the plugin file
                plugin_file = plugin_info.get('file', f"{plugin_id}.py")
                self.load_plugin(plugin_id, plugin_file)

    # ==================== Event Hook System ====================

    def trigger_hook(self, hook_name: str, **kwargs):
        """
        Trigger a hook on all loaded plugins.

        Args:
            hook_name: Name of the hook method (e.g., 'on_room_enter')
            **kwargs: Arguments to pass to the hook

        Returns:
            Dict mapping plugin_id to hook return value
        """
        results = {}

        for plugin_id, plugin in self.loaded_plugins.items():
            try:
                # Check if plugin has this hook method
                if hasattr(plugin, hook_name):
                    hook_method = getattr(plugin, hook_name)
                    if callable(hook_method):
                        result = hook_method(**kwargs)
                        results[plugin_id] = result
            except Exception as e:
                # Error isolation - plugin errors don't crash the system
                print(f"[Plugin] Error in {plugin_id}.{hook_name}: {e}")
                import traceback
                traceback.print_exc()

        return results

    def trigger_hook_with_aggregation(self, hook_name: str, **kwargs) -> Optional[str]:
        """
        Trigger a hook and aggregate string results.

        Useful for UI rendering hooks that return display strings.

        Args:
            hook_name: Name of the hook method
            **kwargs: Arguments to pass to the hook

        Returns:
            Combined string from all plugins, or None if no output
        """
        outputs = []

        for plugin_id, plugin in self.loaded_plugins.items():
            try:
                if hasattr(plugin, hook_name):
                    hook_method = getattr(plugin, hook_name)
                    if callable(hook_method):
                        result = hook_method(**kwargs)
                        if result:  # Only add non-None, non-empty results
                            outputs.append(result)
            except Exception as e:
                print(f"[Plugin] Error in {plugin_id}.{hook_name}: {e}")

        return '\n'.join(outputs) if outputs else None
