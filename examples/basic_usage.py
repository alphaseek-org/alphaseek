"""Example: Basic usage of Alphaseek session management."""

from alphaseek import Config, SessionManager
from alphaseek.agent import AgentExecutor


def main():
    """Demonstrate basic Alphaseek usage with agent execution."""

    # 1. Load configuration
    print("Loading configuration...")
    config = Config.load()

    # Validate API key
    if not config.validate_api_key():
        print("Error: No API key configured")
        print("Set OPENAI_API_KEY environment variable or run setup")
        return

    # 2. Create session manager
    print("Creating session manager...")
    session_manager = SessionManager(config)

    # 3. Create a new session
    print("Creating new session...")
    session = session_manager.create_session(
        title="Example Conversation",
    )
    print(f"Session ID: {session.id}")

    # 4. Initialize agent executor
    print("Initializing agent...")
    agent_executor = AgentExecutor(config, session_id=session.id)

    # 5. Send messages
    print("\nConversation:")
    print("-" * 50)

    messages = [
        "What are the main features of Python?",
        "Can you give me an example of list comprehension?",
    ]

    for user_msg in messages:
        print(f"\nYou: {user_msg}")
        # Collect response from generator
        response_parts = []
        for choice_idx, chunk, is_complete in agent_executor.send_message(user_msg):
            if choice_idx == 0 and not is_complete:
                response_parts.append(chunk)
        response = "".join(response_parts)
        print(f"Assistant: {response}")

        # Session is automatically updated with messages
        # Save session after each exchange
        session_manager.save_session()

    # 6. Display session info
    print("\n" + "-" * 50)
    print("Session summary:")
    print(f"  ID: {session.id}")
    print(f"  Title: {session.title}")
    print(f"  Messages: {session.get_message_count()}")
    print(f"  Created: {session.created_at}")
    print(f"  Updated: {session.updated_at}")

    # 7. List all sessions
    print("\nAll sessions:")
    sessions = session_manager.list_sessions()
    for s in sessions:
        print(f"  - {s.title} ({s.message_count} messages)")

    print("\nSession saved! You can resume it later.")

    # Cleanup
    agent_executor.close()


if __name__ == "__main__":
    main()
