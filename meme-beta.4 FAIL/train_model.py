# train_model.py
"""
TRAIN ML MODEL ON SIMULATION DATA

This trains the ML agent on data collected from simulations.
IMPORTANT: This DOES NOT delete previously saved data!

It:
1. Loads simulation data from database (or JSON files)
2. Prepares features and labels
3. Trains ML model
4. Saves model to NEW file (keeps old models)
5. Updates database with new model info

USAGE:
    python train_model.py --days 7
    python train_model.py --file simulation_data_20250115_120000.json
"""

import sys  # System functions
from pathlib import Path  # File paths
import json  # JSON handling
import numpy as np  # NumPy arrays
import logging  # Logging
from datetime import datetime, timezone, timedelta  # Time handling
from typing import List, Dict, Tuple, Optional  # Type hints
import argparse  # Command line arguments
from dotenv import load_dotenv  # Load .env
import os  # Environment variables

# Add project to path
sys.path.append(str(Path(__file__).parent))

# Our modules
from ml_agent.agent import ContinuousLearningAgent

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


class ModelTrainer:
    """
    Trains ML models on simulation data
    
    Key features:
    - Loads data from DB or JSON files
    - Prepares features from market states
    - Trains agent
    - Saves to NEW model file (keeps old ones)
    - NO DATA DELETION
    """
    
    def __init__(self):
        """Initialize trainer"""
        load_dotenv()
        
        # Agent for training
        self.agent = ContinuousLearningAgent()
        
        # Training data
        self.simulation_records: List[Dict] = []
        self.training_examples: List[Dict] = []
    
    async def load_from_database(self, days: int = 7):
        """
        Load simulation data from database
        
        Args:
            days: Number of days to load
        
        NOTE: This only READS from database, never deletes!
        """
        logger.info(f"Loading simulation data from last {days} days...")
        
        # REPLACE ME: Connect to database and query
        # SELECT * FROM simulations
        # WHERE created_at >= NOW() - INTERVAL '{days} days'
        
        # For now, placeholder
        logger.warning("Database loading not yet implemented")
        logger.info("Use --file to load from JSON instead")
        
        return []
    
    def load_from_file(self, filepath: str) -> List[Dict]:
        """
        Load simulation data from JSON file
        
        Args:
            filepath: Path to JSON file
        
        Returns:
            List of simulation records
        """
        logger.info(f"Loading simulation data from {filepath}...")
        
        path = Path(filepath)
        if not path.exists():
            logger.error(f"File not found: {filepath}")
            return []
        
        with open(path, 'r') as f:
            data = json.load(f)
        
        logger.info(f"✅ Loaded {len(data)} simulation records")
        return data
    
    def prepare_training_data(
        self,
        simulation_records: List[Dict]
    ) -> Tuple[List[np.ndarray], List[float]]:
        """
        Prepare features and labels from simulation records
        
        Args:
            simulation_records: List of simulation records
        
        Returns:
            (X, y) tuple where:
            - X: Feature vectors (list of numpy arrays)
            - y: Labels (rewards/PnLs)
        
        Each simulation record has:
        - entry_state: Market state at entry
        - exit_state: Market state at exit
        - pnl_pct: PnL percentage
        - hold_duration_min: How long held
        """
        X = []  # Feature vectors
        y = []  # Labels (rewards)
        
        for record in simulation_records:
            # Extract features from entry state
            entry_state = record['entry_state']
            
            # Convert to feature vector (same as agent uses)
            features = self._state_to_features(entry_state)
            
            # Calculate reward
            pnl_pct = record['pnl_pct']
            hold_duration_min = record['hold_duration_min']
            reward = self._calculate_reward(pnl_pct, hold_duration_min)
            
            X.append(features)
            y.append(reward)
        
        logger.info(f"✅ Prepared {len(X)} training examples")
        return X, y
    
    def _state_to_features(self, state: Dict) -> np.ndarray:
        """
        Convert market state to feature vector
        
        Args:
            state: Market state dict
        
        Returns:
            Feature vector (numpy array)
        
        IMPORTANT: This must match what agent expects!
        """
        # Extract features in fixed order
        features = [
            state.get('price_usd', 0),
            state.get('market_cap_usd', 0) / 1000000,  # Normalize
            state.get('liquidity_usd', 0) / 100000,
            state.get('volume_1min', 0) / 1000,
            state.get('volume_5min', 0) / 10000,
            state.get('price_change_1min', 0),
            state.get('price_change_5min', 0),
            state.get('price_volatility_1min', 0) * 1000,  # Scale up
            state.get('buy_sell_ratio', 1.0),
            state.get('buy_pressure', 0),
            state.get('sell_pressure', 0),
            state.get('unique_buyers_5min', 0) / 10,
            state.get('unique_sellers_5min', 0) / 10,
            state.get('buyer_seller_ratio', 1.0),
            state.get('momentum_1min', 0) * 1000000,  # Scale up
            state.get('momentum_5min', 0) * 1000000,
            state.get('acceleration', 0) * 1000000,
            state.get('trades_per_min', 0) / 10,
            state.get('volume_trend', 0),
            # Add more features as needed...
        ]
        
        # Pad to agent's state_dim (50 by default)
        while len(features) < 50:
            features.append(0.0)
        
        return np.array(features[:50], dtype=np.float32)
    
    def _calculate_reward(
        self,
        pnl_pct: float,
        hold_duration_min: float
    ) -> float:
        """
        Calculate reward for training
        
        Args:
            pnl_pct: PnL percentage
            hold_duration_min: Hold duration in minutes
        
        Returns:
            Reward value
        """
        # Base reward from PnL
        reward = pnl_pct / 100.0
        
        # Time bonus (prefer faster wins)
        if pnl_pct > 0:
            time_bonus = max(0, 1.0 - (hold_duration_min / 60.0))
            reward += time_bonus * 0.1
        
        return reward
    
    def train(
        self,
        X: List[np.ndarray],
        y: List[float],
        epochs: int = 100
    ):
        """
        Train agent on data
        
        Args:
            X: Feature vectors
            y: Labels (rewards)
            epochs: Number of training epochs
        """
        logger.info(f"Training agent on {len(X)} examples for {epochs} epochs...")
        
        # Convert to numpy arrays
        X_array = np.array(X)
        y_array = np.array(y)
        
        # Training loop
        for epoch in range(epochs):
            # Shuffle data
            indices = np.random.permutation(len(X))
            X_shuffled = X_array[indices]
            y_shuffled = y_array[indices]
            
            # Train in mini-batches
            batch_size = 32
            total_loss = 0.0
            
            for i in range(0, len(X), batch_size):
                batch_X = X_shuffled[i:i+batch_size]
                batch_y = y_shuffled[i:i+batch_size]
                
                # Forward pass
                batch_loss = 0.0
                for x, target in zip(batch_X, batch_y):
                    q_values = self.agent.forward(x)
                    # Loss = (Q - target)^2
                    loss = ((q_values[0] - target) ** 2).mean()
                    batch_loss += loss
                
                total_loss += batch_loss / len(batch_X)
            
            avg_loss = total_loss / max(1, len(X) // batch_size)
            
            # Print progress
            if (epoch + 1) % 10 == 0:
                logger.info(f"Epoch {epoch+1}/{epochs}, Loss: {avg_loss:.6f}")
        
        logger.info("✅ Training complete!")
    
    def save_model(self) -> str:
        """
        Save trained model to NEW file
        
        Returns:
            Model filepath
        
        IMPORTANT: This creates a NEW file, keeping old models!
        Format: agent_YYYYMMDD_HHMMSS.npz
        """
        # Create models directory if doesn't exist
        models_dir = Path("models")
        models_dir.mkdir(exist_ok=True)
        
        # Generate unique filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        model_filename = f"agent_{timestamp}.npz"
        model_path = models_dir / model_filename
        
        # Save model
        self.agent.save(str(model_path))
        
        logger.info(f"💾 Model saved to {model_path}")
        logger.info(f"📁 Previous models are KEPT in {models_dir}/")
        
        return str(model_path)
    
    async def update_database_with_model(self, model_path: str):
        """
        Update database with new model info
        
        Args:
            model_path: Path to saved model
        
        NOTE: This only INSERTS, never deletes old model records!
        """
        logger.info("Updating database with new model info...")
        
        # REPLACE ME: Connect to database and INSERT
        # INSERT INTO models (model_path, trained_at, stats)
        # VALUES (?, ?, ?)
        # This should APPEND to table, not replace!
        
        logger.warning("Database update not yet implemented")
    
    async def run(
        self,
        days: Optional[int] = None,
        filepath: Optional[str] = None,
        epochs: int = 100
    ):
        """
        Complete training pipeline
        
        Args:
            days: Days of data from database (if using DB)
            filepath: JSON file to load (if using file)
            epochs: Training epochs
        """
        print("=" * 80)
        print("🧠 ML MODEL TRAINING")
        print("=" * 80)
        print()
        
        # STEP 1: Load simulation data
        if filepath:
            # Load from JSON file
            self.simulation_records = self.load_from_file(filepath)
        elif days:
            # Load from database
            self.simulation_records = await self.load_from_database(days)
        else:
            # Try to find latest JSON file
            logger.info("No source specified, looking for latest JSON file...")
            json_files = sorted(Path('.').glob('simulation_data_*.json'))
            if json_files:
                latest_file = json_files[-1]
                logger.info(f"Found: {latest_file}")
                self.simulation_records = self.load_from_file(str(latest_file))
            else:
                logger.error("No simulation data found!")
                logger.info("\nOptions:")
                logger.info("  1. Run: python simulation_runner.py --hours 4")
                logger.info("  2. Then: python train_model.py --file simulation_data_*.json")
                return
        
        if len(self.simulation_records) == 0:
            logger.error("No simulation data to train on!")
            return
        
        # STEP 2: Prepare training data
        X, y = self.prepare_training_data(self.simulation_records)
        
        if len(X) == 0:
            logger.error("No training examples prepared!")
            return
        
        # STEP 3: Train model
        self.train(X, y, epochs=epochs)
        
        # STEP 4: Save model (creates NEW file)
        model_path = self.save_model()
        
        # STEP 5: Update database (optional)
        await self.update_database_with_model(model_path)
        
        print()
        print("=" * 80)
        print("✅ TRAINING COMPLETE!")
        print("=" * 80)
        print()
        print(f"📁 Model saved: {model_path}")
        print(f"📊 Trained on: {len(X)} examples")
        print()
        print("Next steps:")
        print("  1. Test model: python cli.py evaluate --model-id agent_YYYYMMDD_HHMMSS")
        print("  2. Run live: python cli.py run")
        print()


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Train ML model on simulation data')
    
    # Data source (mutually exclusive)
    source_group = parser.add_mutually_exclusive_group()
    source_group.add_argument('--days', type=int, help='Days of data from database')
    source_group.add_argument('--file', type=str, help='JSON file to load')
    
    # Training parameters
    parser.add_argument('--epochs', type=int, default=100, help='Training epochs')
    
    args = parser.parse_args()
    
    # Create trainer and run
    trainer = ModelTrainer()
    await trainer.run(
        days=args.days,
        filepath=args.file,
        epochs=args.epochs
    )


if __name__ == "__main__":
    import asyncio
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nTraining cancelled")
