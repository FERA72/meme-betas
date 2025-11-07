# ml_agent/live_state.py
from typing import Dict, Optional
from datetime import datetime, timezone


class LiveStateManager:
    def __init__(self):
        self.states: Dict[str, Dict] = {}
    
    def update_state(self, mint: str, state: Dict):
        self.states[mint] = {
            **state,
            'updated_at': datetime.now(timezone.utc)
        }
    
    def get_state(self, mint: str) -> Optional[Dict]:
        return self.states.get(mint)
    
    def get_all_states(self) -> Dict[str, Dict]:
        return self.states.copy()
