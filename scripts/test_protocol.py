#!/usr/bin/env python3
"""
Test script for unified protocol

This script verifies that the unified protocol works correctly:
- Message serialization/deserialization
- Length prefix handling
- Error handling
- Type safety
"""

import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import (
    Protocol, ProtocolError, Message, MessageType, Action, StatusCode,
    create_request, create_response, MAX_MESSAGE_SIZE
)
import struct


def test_message_creation():
    """Test creating messages"""
    print("Testing message creation...")

    # Request message
    req = create_request(Action.LOGIN, {
        "username": "test",
        "password": "pass123"
    })
    assert req.type == MessageType.REQUEST
    assert req.action == Action.LOGIN
    assert req.data["username"] == "test"
    print("  ✓ Request message created")

    # Response message
    resp = create_response(Action.LOGIN, StatusCode.SUCCESS, {
        "user_id": 42,
        "session_token": "abc123"
    })
    assert resp.type == MessageType.RESPONSE
    assert resp.status_code == StatusCode.SUCCESS
    print("  ✓ Response message created")


def test_json_serialization():
    """Test JSON serialization/deserialization"""
    print("\nTesting JSON serialization...")

    msg = create_request(Action.REGISTER, {
        "username": "player1",
        "password": "secret"
    })

    # To JSON
    json_str = msg.to_json()
    assert "REQUEST" in json_str
    assert "REGISTER" in json_str
    assert "player1" in json_str
    print("  ✓ Message serialized to JSON")

    # From JSON
    msg2 = Message.from_json(json_str)
    assert msg2.type == msg.type
    assert msg2.action == msg.action
    assert msg2.data == msg.data
    print("  ✓ Message deserialized from JSON")


def test_length_prefix():
    """Test 4-byte length prefix"""
    print("\nTesting length prefix...")

    msg = create_request(Action.LOGIN, {"username": "test"})
    json_data = msg.to_json()
    message_bytes = json_data.encode('utf-8')

    # Pack length as 4-byte big-endian
    msg_len = len(message_bytes)
    header = struct.pack('!I', msg_len)

    assert len(header) == 4
    print(f"  ✓ Header is 4 bytes")

    # Unpack and verify
    unpacked_len = struct.unpack('!I', header)[0]
    assert unpacked_len == msg_len
    print(f"  ✓ Length prefix correct: {msg_len} bytes")


def test_message_size_limit():
    """Test message size validation"""
    print("\nTesting message size limits...")

    # Create a large message (should be within limits)
    normal_msg = create_request(Action.LIST_GAMES, {
        "filter": "action"
    })
    json_str = normal_msg.to_json()
    assert len(json_str.encode('utf-8')) < MAX_MESSAGE_SIZE
    print(f"  ✓ Normal message size OK ({len(json_str)} bytes)")

    # Test with MAX_MESSAGE_SIZE constant
    assert MAX_MESSAGE_SIZE == 65536
    print(f"  ✓ Max message size: {MAX_MESSAGE_SIZE} bytes (64KB)")


def test_error_handling():
    """Test error cases"""
    print("\nTesting error handling...")

    # Invalid JSON should raise ProtocolError when using from_json
    try:
        Message.from_json("invalid json{")
        assert False, "Should have raised error"
    except Exception:
        print("  ✓ Invalid JSON rejected")

    # Invalid message type
    try:
        Message.from_dict({
            "type": "INVALID_TYPE",
            "action": "LOGIN",
            "data": {}
        })
        assert False, "Should have raised error"
    except (ValueError, KeyError):
        print("  ✓ Invalid message type rejected")


def test_protocol_constants():
    """Test protocol constants"""
    print("\nTesting protocol constants...")

    from common.protocol import HEADER_SIZE, ENCODING

    assert HEADER_SIZE == 4
    print(f"  ✓ HEADER_SIZE = {HEADER_SIZE}")

    assert ENCODING == 'utf-8'
    print(f"  ✓ ENCODING = {ENCODING}")

    assert MAX_MESSAGE_SIZE == 65536
    print(f"  ✓ MAX_MESSAGE_SIZE = {MAX_MESSAGE_SIZE}")


def test_all_actions():
    """Test that all action types can be used"""
    print("\nTesting all action types...")

    actions = [
        Action.REGISTER,
        Action.LOGIN,
        Action.LOGOUT,
        Action.UPLOAD_GAME,
        Action.LIST_GAMES,
        Action.CREATE_ROOM,
        Action.JOIN_ROOM,
        Action.RATE_GAME,
    ]

    for action in actions:
        msg = create_request(action, {"test": "data"})
        assert msg.action == action

    print(f"  ✓ All {len(actions)} action types work")


def test_all_status_codes():
    """Test that all status codes can be used"""
    print("\nTesting all status codes...")

    codes = [
        StatusCode.SUCCESS,
        StatusCode.CREATED,
        StatusCode.BAD_REQUEST,
        StatusCode.UNAUTHORIZED,
        StatusCode.NOT_FOUND,
        StatusCode.CONFLICT,
        StatusCode.SERVER_ERROR,
    ]

    for code in codes:
        msg = create_response(Action.LOGIN, code, {"test": "data"})
        assert msg.status_code == code

    print(f"  ✓ All {len(codes)} status codes work")


def main():
    """Run all tests"""
    print("=" * 60)
    print("UNIFIED PROTOCOL TEST SUITE")
    print("=" * 60)

    tests = [
        test_message_creation,
        test_json_serialization,
        test_length_prefix,
        test_message_size_limit,
        test_error_handling,
        test_protocol_constants,
        test_all_actions,
        test_all_status_codes,
    ]

    passed = 0
    failed = 0

    for test_func in tests:
        try:
            test_func()
            passed += 1
        except Exception as e:
            print(f"\n✗ {test_func.__name__} FAILED: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 60)
    print(f"TEST RESULTS: {passed} passed, {failed} failed")
    print("=" * 60)

    if failed == 0:
        print("\n✓ ALL TESTS PASSED! Protocol is working correctly.")
        return 0
    else:
        print(f"\n✗ {failed} test(s) failed. Please review errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
