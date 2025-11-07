# api/server.py
"""
API Server - REST endpoints for Beta.3 ML

Endpoints:
- GET  /health              - Health check
- POST /simulate            - Start simulation for a mint
- GET  /simulate/<run_id>   - Get simulation status
- POST /simulate/<run_id>/pause   - Pause simulation
- POST /simulate/<run_id>/resume  - Resume simulation
- POST /simulate/<run_id>/stop    - Stop simulation
- GET  /strategies          - List strategies
- GET  /runs                - List runs
- GET  /runs/<run_id>/stats - Get run statistics

This server is what Beta.2 Discord bot calls when user clicks chart button.

NOTE: Requires Flask
Install with: pip install flask flask-cors
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import logging
from typing import Dict
from datetime import datetime
import threading

# Import our modules
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from strategy_compiler.compiler import StrategyCompiler
from sim_engine.sim_engine import SimEngine, SimConfig
from db.schemas import get_connection

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__)
CORS(app)  # Allow cross-origin requests

# Global state
active_simulations: Dict[str, SimEngine] = {}  # run_id -> SimEngine
compiler = StrategyCompiler()


# ============================================================================
# ENDPOINTS
# ============================================================================

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'active_simulations': len(active_simulations)
    })


@app.route('/simulate', methods=['POST'])
def start_simulate():
    """
    Start a new simulation.
    
    POST /simulate
    Body: {
        "mint": "ABC123...",
        "strategy_id": "momentum_flow_v1",
        "bankroll": 10000,
        "discord_webhook": "https://..." (optional)
    }
    
    Returns: {
        "run_id": "sim_20250109_ABC123_momentum",
        "status": "started",
        "mint": "ABC123..."
    }
    """
    try:
        data = request.get_json()
        
        # Validate required fields
        required = ['mint', 'strategy_id', 'bankroll']
        for field in required:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        mint = data['mint']
        strategy_id = data['strategy_id']
        bankroll = float(data['bankroll'])
        discord_webhook = data.get('discord_webhook')
        
        # Generate run ID
        run_id = f"sim_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{mint[:8]}_{strategy_id}"
        
        # Load and compile strategy
        strategy_path = f"strategies/{strategy_id}.yaml"
        
        if not os.path.exists(strategy_path):
            return jsonify({'error': f'Strategy not found: {strategy_id}'}), 404
        
        logger.info(f"Compiling strategy: {strategy_path}")
        policy = compiler.compile_strategy(strategy_path)
        
        # Create simulation config
        config = SimConfig(
            run_id=run_id,
            mint=mint,
            strategy_id=strategy_id,
            initial_bankroll=bankroll,
            mode='paper',
            discord_webhook_url=discord_webhook
        )
        
        # Create simulation engine
        sim = SimEngine(policy, config)
        
        # Start simulation
        sim.start()
        
        # Store in active simulations
        active_simulations[run_id] = sim
        
        logger.info(f"✅ Started simulation: {run_id}")
        
        return jsonify({
            'run_id': run_id,
            'status': 'started',
            'mint': mint,
            'strategy_id': strategy_id,
            'bankroll': bankroll
        }), 201
        
    except Exception as e:
        logger.error(f"Error starting simulation: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/simulate/<run_id>', methods=['GET'])
def get_simulate_status(run_id):
    """
    Get simulation status.
    
    GET /simulate/<run_id>
    
    Returns: {
        "run_id": "...",
        "status": "running",
        "bankroll": 10500.00,
        "pnl": 500.00,
        "pnl_pct": 5.0,
        "positions": 1,
        "trades": 5
    }
    """
    try:
        # Check if simulation is active
        if run_id in active_simulations:
            sim = active_simulations[run_id]
            state = sim.get_state()
            stats = sim.risk_mgr.get_stats()
            
            return jsonify({
                'run_id': run_id,
                'status': state.status,
                'mint': state.mint,
                'bankroll': stats['bankroll'],
                'pnl': stats['total_pnl'],
                'pnl_pct': stats['total_pnl_pct'],
                'positions': stats['open_positions'],
                'trades': state.total_trades,
                'last_update': state.last_update.isoformat()
            })
        
        # Check database
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM runs WHERE id = %s
        """, (run_id,))
        
        row = cursor.fetchone()
        
        if not row:
            cursor.close()
            conn.close()
            return jsonify({'error': 'Run not found'}), 404
        
        columns = [desc[0] for desc in cursor.description]
        run_data = dict(zip(columns, row))
        
        cursor.close()
        conn.close()
        
        return jsonify({
            'run_id': run_id,
            'status': run_data['status'],
            'mint': run_data['mint'],
            'bankroll': float(run_data['bankroll_end'] or run_data['bankroll_start']),
            'pnl': float(run_data['total_pnl'] or 0),
            'pnl_pct': float(run_data['total_pnl_pct'] or 0),
            'trades': run_data['num_trades'] or 0,
            'started_at': run_data['started_at'].isoformat() if run_data['started_at'] else None
        })
        
    except Exception as e:
        logger.error(f"Error getting simulation status: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/simulate/<run_id>/pause', methods=['POST'])
def pause_simulate(run_id):
    """Pause simulation"""
    if run_id not in active_simulations:
        return jsonify({'error': 'Simulation not active'}), 404
    
    sim = active_simulations[run_id]
    sim.pause()
    
    return jsonify({'status': 'paused'})


@app.route('/simulate/<run_id>/resume', methods=['POST'])
def resume_simulate(run_id):
    """Resume simulation"""
    if run_id not in active_simulations:
        return jsonify({'error': 'Simulation not active'}), 404
    
    sim = active_simulations[run_id]
    sim.resume()
    
    return jsonify({'status': 'resumed'})


@app.route('/simulate/<run_id>/stop', methods=['POST'])
def stop_simulate(run_id):
    """Stop simulation"""
    if run_id not in active_simulations:
        return jsonify({'error': 'Simulation not active'}), 404
    
    sim = active_simulations[run_id]
    sim.stop()
    
    # Remove from active
    del active_simulations[run_id]
    
    return jsonify({'status': 'stopped'})


@app.route('/strategies', methods=['GET'])
def list_strategies():
    """List available strategies"""
    try:
        strategies = []
        
        # Scan strategies directory
        strategies_dir = 'strategies'
        if os.path.exists(strategies_dir):
            for filename in os.listdir(strategies_dir):
                if filename.endswith('.yaml'):
                    strategy_id = filename.replace('.yaml', '')
                    
                    # Try to load strategy metadata
                    try:
                        import yaml
                        with open(f"{strategies_dir}/{filename}", 'r') as f:
                            spec = yaml.safe_load(f)
                            
                        strategies.append({
                            'id': strategy_id,
                            'name': spec['meta']['name'],
                            'version': spec['meta']['version'],
                            'description': spec['meta']['description'],
                            'tags': spec['meta'].get('tags', [])
                        })
                    except Exception as e:
                        logger.error(f"Error loading strategy {filename}: {e}")
        
        return jsonify({'strategies': strategies})
        
    except Exception as e:
        logger.error(f"Error listing strategies: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/runs', methods=['GET'])
def list_runs():
    """List recent runs"""
    try:
        limit = int(request.args.get('limit', 10))
        mode = request.args.get('mode')
        
        conn = get_connection()
        cursor = conn.cursor()
        
        query = "SELECT * FROM runs"
        params = []
        
        if mode:
            query += " WHERE mode = %s"
            params.append(mode)
        
        query += " ORDER BY started_at DESC LIMIT %s"
        params.append(limit)
        
        cursor.execute(query, params)
        
        columns = [desc[0] for desc in cursor.description]
        runs = []
        
        for row in cursor.fetchall():
            run_data = dict(zip(columns, row))
            # Convert datetime to ISO string
            for key in ['started_at', 'ended_at', 'created_at', 'updated_at']:
                if run_data.get(key):
                    run_data[key] = run_data[key].isoformat()
            # Convert Decimal to float
            for key in ['bankroll_start', 'bankroll_end', 'total_pnl', 'total_pnl_pct', 'max_drawdown_pct', 'sharpe_ratio']:
                if run_data.get(key):
                    run_data[key] = float(run_data[key])
            runs.append(run_data)
        
        cursor.close()
        conn.close()
        
        return jsonify({'runs': runs})
        
    except Exception as e:
        logger.error(f"Error listing runs: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Beta.3 ML API Server')
    parser.add_argument('--port', type=int, default=8765, help='Port to run server on')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    parser.add_argument('--debug', action='store_true', help='Run in debug mode')
    
    args = parser.parse_args()
    
    print("\n" + "="*60)
    print("Beta.3 ML API Server")
    print("="*60)
    print(f"\nStarting server on {args.host}:{args.port}...")
    print("\nEndpoints:")
    print("  GET  /health")
    print("  POST /simulate")
    print("  GET  /simulate/<run_id>")
    print("  POST /simulate/<run_id>/pause")
    print("  POST /simulate/<run_id>/resume")
    print("  POST /simulate/<run_id>/stop")
    print("  GET  /strategies")
    print("  GET  /runs")
    print("\n" + "="*60 + "\n")
    
    app.run(host=args.host, port=args.port, debug=args.debug)
