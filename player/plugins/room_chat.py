"""
Room Chat Plugin - Portable Event-Driven Version

Enables chat functionality in game rooms using the hook system.
This plugin is completely portable - no hardcoded integration needed!
"""

import sys
import os

# Add parent directory to path for imports
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

from plugin_system import BasePlugin
from typing import Dict, Any, Optional


class RoomChatPlugin(BasePlugin):
    """
    Portable chat plugin using event-driven architecture.

    This plugin demonstrates how to extend functionality without
    modifying core code - it only implements hooks!
    """

    def __init__(self, plugin_info):
        super().__init__(plugin_info)
        self.chat_history = {}  # room_id -> list of messages
        self.current_room = None
        self.max_messages_display = 5

    # ==================== Lifecycle Methods ====================

    def on_install(self) -> bool:
        """Called when plugin is first installed."""
        print(f"[{self.name}] Installing chat plugin...")
        return True

    def on_load(self) -> bool:
        """Called when plugin is loaded/enabled."""
        print(f"[{self.name}] Chat plugin ready!")
        self.chat_history = {}
        return True

    def on_unload(self) -> bool:
        """Called when plugin is disabled."""
        print(f"[{self.name}] Chat plugin unloaded")
        self.chat_history = {}
        return True

    def on_uninstall(self) -> bool:
        """Called when plugin is completely removed."""
        print(f"[{self.name}] Chat plugin removed")
        return True

    # ==================== Event Hooks (The Magic!) ====================

    def on_room_enter(self, room_id: int, game_name: str, **kwargs) -> None:
        """
        Hook: Called when player enters a room.

        Initialize chat for this room.
        """
        self.current_room = room_id
        if room_id not in self.chat_history:
            self.chat_history[room_id] = []
        print(f"[Chat] Room chat enabled! Type messages to chat, or ENTER to start game.")

    def on_room_exit(self, room_id: int, **kwargs) -> None:
        """
        Hook: Called when player exits room.
        """
        self.current_room = None

    def on_room_input(self, user_input: str, room_id: int, lobby_client=None, **kwargs) -> Optional[str]:
        """
        Hook: Called when user types in room.

        If input is not empty and not a command, treat it as a chat message.

        Returns:
            user_input if it's a game command (ENTER), True if consumed as chat
        """
        if not user_input.strip():
            # Empty input = start game signal
            return user_input

        # This is a chat message!
        # Add to local history
        self._add_message(room_id, f"You: {user_input}")

        # Send to server to broadcast to all room members
        if lobby_client:
            lobby_client.send_plugin_message(
                room_id=room_id,
                plugin_id='room_chat',
                data={
                    'message': user_input,
                    'sender': lobby_client.username
                }
            )

        # Return True to indicate we consumed this input
        return True

    def render_room_ui(self, room_data: Dict[str, Any], **kwargs) -> Optional[str]:
        """
        Hook: Render chat UI in room screen.

        Returns:
            String to display in room UI
        """
        room_id = room_data.get('room_id')
        if not room_id or room_id not in self.chat_history:
            return None

        messages = self.chat_history[room_id]
        if not messages:
            return "\n💬 Chat (no messages yet - type to chat, ENTER to start)"

        # Show recent messages
        recent = messages[-self.max_messages_display:]
        lines = ["\n💬 Recent Chat:"]
        lines.extend(f"   {msg}" for msg in recent)
        lines.append("   (Type to chat, ENTER to start game)")

        return "\n".join(lines)

    def on_game_start(self, game_name: str, room_id: int, **kwargs) -> None:
        """
        Hook: Called when game starts.

        Could save chat history, or clear it, etc.
        """
        print(f"[Chat] Game starting - chat paused")

    def on_game_end(self, game_name: str, **kwargs) -> None:
        """
        Hook: Called when game ends.
        """
        print(f"[Chat] Game ended - you can chat again in lobby")

    def on_plugin_message(self, plugin_id: str, data: Dict[str, Any], room_id: int, **kwargs) -> None:
        """
        Hook: Called when a plugin message is received.

        Handle incoming chat messages from other players.
        """
        if plugin_id == 'room_chat':
            sender = data.get('sender', 'Unknown')
            message = data.get('message', '')

            # Add to chat history
            self._add_message(room_id, f"{sender}: {message}")

            # Display the message
            print(f"\n[Chat] {sender}: {message}")

    # ==================== Helper Methods ====================

    def _add_message(self, room_id: int, message: str) -> None:
        """
        Add a message to chat history.

        Args:
            room_id: Room ID
            message: Message text
        """
        if room_id not in self.chat_history:
            self.chat_history[room_id] = []

        self.chat_history[room_id].append(message)

        # Keep only recent messages
        max_history = 50
        if len(self.chat_history[room_id]) > max_history:
            self.chat_history[room_id] = self.chat_history[room_id][-max_history:]
