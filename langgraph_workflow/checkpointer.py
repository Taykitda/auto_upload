from langgraph.checkpoint.memory import MemorySaver


class CheckpointerManager:
    def __init__(self):
        self.memory = MemorySaver()

    def close(self):
        return None


checkpointer_manager = CheckpointerManager()
