"""Example: Resuming a previous session."""

from alphaseek import Config, SessionManager
from alphaseek.agent import AgentExecutor


def main():
    """Demonstrate resuming a previous session."""

    # 1. Load configuration
    config = Config.load()

    if not config.validate_api_key():
        print("Error: No API key configured")
        return

    # 2. Create session manager
    session_manager = SessionManager(config)

    # 3. List available sessions
    sessions = session_manager.list_sessions()

    if not sessions:
        print("No sessions found. Create a session first!")
        return

    print("Available sessions:")
    for i, session in enumerate(sessions, 1):
        print(f"{i}. {session.title}")
        print(f"   ID: {session.id}")
        print(f"   Messages: {session.message_count}")
        print(f"   Last updated: {session.updated_at}")
        print()

    # 4. Load the last session
    print("Loading most recent session...")
    session = session_manager.get_last_session()

    if not session:
        print("Failed to load session")
        return

    print(f"\nResumed: {session.title}")
    print(f"Session has {session.get_message_count()} messages")

    # 5. Display conversation history
    print("\n" + "=" * 70)
    print("Conversation History:")
    print("=" * 70)

    for message in session.messages:
        role_label = {
            "user": "You",
            "assistant": "Assistant",
            "system": "System",
        }[message.role]

        print(f"\n{role_label}: {message.content}")
        print(f"  [{message.timestamp.strftime('%Y-%m-%d %H:%M:%S')}]")

    # 6. Continue the conversation
    print("\n" + "=" * 70)
    print("Continue the conversation:")
    print("=" * 70)

    agent_executor = AgentExecutor(config, session_id=session.id)

    # Send a follow-up message
    user_msg = "Can you summarize what we discussed?"
    print(f"\nYou: {user_msg}")

    # Collect response from generator
    response_parts = []
    for choice_idx, chunk, is_complete in agent_executor.send_message(user_msg):
        if choice_idx == 0 and not is_complete:
            response_parts.append(chunk)
    response = "".join(response_parts)
    print(f"Assistant: {response}")

    # Save session
    session_manager.save_session()

    print(f"\nSession now has {session.get_message_count()} messages")
    print("Session saved!")

    # Cleanup
    agent_executor.close()


if __name__ == "__main__":
    main()
