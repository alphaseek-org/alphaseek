"""Example: Using streaming responses."""

from alphaseek import Config, SessionManager
from alphaseek.agent import AgentExecutor


def main():
    """Demonstrate streaming response handling.

    Note: Remote execution returns full responses (not streaming).
    This example shows how to handle the response generator.
    """

    # 1. Load configuration
    print("Loading configuration...")
    config = Config.load()

    if not config.validate_api_key():
        print("Error: No API key configured")
        print("Set OPENAI_API_KEY environment variable or run setup")
        return

    # 2. Create session manager
    session_manager = SessionManager(config)

    # 3. Create a new session
    session = session_manager.create_session(
        title="Streaming Example",
    )
    print(f"Session ID: {session.id}\n")

    # 4. Initialize agent executor
    agent_executor = AgentExecutor(config, session_id=session.id)

    # 5. Send message
    user_message = "Write a haiku about programming."
    print(f"You: {user_message}\n")
    print("Assistant: ", end="", flush=True)

    # Track multiple responses if any
    current_choice = 0
    choice_buffers = {}

    try:
        for choice_idx, chunk, is_complete in agent_executor.send_message(user_message):
            if is_complete:
                # Choice is complete
                if choice_idx != current_choice:
                    # Multiple choices - show separator
                    print(f"\n\n--- Response {choice_idx + 1} ---")
                    current_choice = choice_idx
                continue

            # Handle multiple choices
            if choice_idx != current_choice:
                # New choice started
                print(f"\n\n--- Response {choice_idx + 1} ---\n", end="", flush=True)
                current_choice = choice_idx

            # Print chunk
            print(chunk, end="", flush=True)

            # Store in buffer
            if choice_idx not in choice_buffers:
                choice_buffers[choice_idx] = ""
            choice_buffers[choice_idx] += chunk

        print("\n")  # New line after streaming completes

        # Save session after streaming is complete
        session_manager.save_session()

    except KeyboardInterrupt:
        print("\n\n[Interrupted by user]")
        # Still save what we got
        session_manager.save_session()
    except Exception as e:
        print(f"\n\nError during execution: {e}")
        return
    finally:
        # Cleanup
        agent_executor.close()

    # 6. Display session info
    print("-" * 50)
    print("Session summary:")
    print(f"  Messages: {session.get_message_count()}")
    print("  Session saved!")


if __name__ == "__main__":
    main()
