from flask import Flask, request, render_template, redirect, url_for, jsonify
import json
import time
from hashlib import sha256
from uuid import uuid4
from collections import defaultdict

app = Flask(__name__)

# ------------------------
# Blockchain Components
# ------------------------
class Block:
    def __init__(self, index, timestamp, transactions, previous_hash, nonce=0):
        self.index = index
        self.timestamp = timestamp
        self.transactions = transactions
        self.previous_hash = previous_hash
        self.nonce = nonce
        self.hash = self.compute_hash()

    def compute_hash(self):
        block_string = json.dumps(self.__dict__, sort_keys=True)
        return sha256(block_string.encode()).hexdigest()

class Blockchain:
    def __init__(self):
        self.chain = []
        self.current_transactions = []
        self.difficulty = 3
        self.balances = defaultdict(float)
        self.create_genesis_block()

    def create_genesis_block(self):
        genesis_block = Block(0, time.time(), [], "0")
        self.chain.append(genesis_block)

    def get_last_block(self):
        return self.chain[-1]

    def add_transaction(self, sender, recipient, amount):
        amount = float(amount)
        if sender != "MINER" and self.balances[sender] < amount:
            return False
        self.current_transactions.append({
            'sender': sender,
            'recipient': recipient,
            'amount': amount,
            'timestamp': time.time()
        })
        if sender != "MINER":
            self.balances[sender] -= amount
        self.balances[recipient] += amount
        return True

    def proof_of_work(self, block):
        block.nonce = 0
        block.hash = block.compute_hash()
        while not block.hash.startswith('0' * self.difficulty):
            block.nonce += 1
            block.hash = block.compute_hash()
        return block.hash

    def mine_block(self, miner):
        if not self.current_transactions:
            return None
        self.add_transaction("MINER", miner, 10.0)
        last_block = self.get_last_block()
        new_block = Block(index=last_block.index + 1,
                          timestamp=time.time(),
                          transactions=self.current_transactions[:],
                          previous_hash=last_block.hash)
        new_block.hash = self.proof_of_work(new_block)
        self.chain.append(new_block)
        self.current_transactions = []
        return new_block

    def to_dict(self):
        return [block.__dict__ for block in self.chain]

    def get_transaction_history(self):
        history = []
        for block in self.chain:
            for txn in block.transactions:
                txn_copy = txn.copy()
                txn_copy['block'] = block.index
                history.append(txn_copy)
        return history

# ------------------------
# Scam Reports Storage
# ------------------------
scam_reports = []

# ------------------------
# App Initialization
# ------------------------
blockchain = Blockchain()
blockchain.balances['alice'] = 50
blockchain.balances['bob'] = 30
blockchain.balances['carol'] = 20
node_id = str(uuid4()).replace('-', '')

# To track invited users and avoid duplicate rewards
invited_users = set()

# ------------------------
# Flask Routes
# ------------------------
@app.route('/')
def index():
    return render_template('index.html', balances=blockchain.balances)

@app.route('/send', methods=['POST'])
def send():
    sender = request.form['sender']
    recipient = request.form['recipient']
    amount = request.form['amount']
    success = blockchain.add_transaction(sender, recipient, amount)
    if not success:
        return "Insufficient funds!", 400
    return redirect(url_for('index'))

@app.route('/mine', methods=['POST'])
def mine():
    miner = request.form['miner']
    new_block = blockchain.mine_block(miner)
    if not new_block:
        return "Nothing to mine!"
    return redirect(url_for('index'))

@app.route('/chain')
def get_chain():
    return jsonify(blockchain.to_dict())

@app.route('/balances')
def get_balances():
    return jsonify(blockchain.balances)

@app.route('/transactions')
def get_transactions():
    return jsonify(blockchain.get_transaction_history())

# Scam report POST route
@app.route('/report_scam', methods=['POST'])
def report_scam():
    txn_id = request.form.get('txn_id')
    reason = request.form.get('reason', '')
    if not txn_id:
        return "Transaction ID required!", 400
    scam_reports.append({
        'txn_id': txn_id,
        'reason': reason,
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())
    })
    return redirect(url_for('index'))

# Scam reports GET route
@app.route('/scam_reports')
def get_scam_reports():
    return jsonify(scam_reports)

@app.route('/api/send', methods=['POST'])
def api_send():
    data = request.get_json()
    if not all(k in data for k in ('sender', 'recipient', 'amount')):
        return jsonify({"error": "Missing fields"}), 400
    success = blockchain.add_transaction(data['sender'], data['recipient'], data['amount'])
    if not success:
        return jsonify({"error": "Insufficient balance"}), 400
    return jsonify({"message": "Transaction added"}), 201

@app.route('/api/mine', methods=['POST'])
def api_mine():
    data = request.get_json()
    if 'miner' not in data:
        return jsonify({"error": "Miner address required"}), 400
    block = blockchain.mine_block(data['miner'])
    if not block:
        return jsonify({"error": "No transactions to mine"}), 400
    return jsonify(block.__dict__), 201

# ------------------------
# Invite friends route (NEW)
# ------------------------
@app.route('/invite', methods=['POST'])
def invite():
    inviter = request.form.get('inviter')
    invitee = request.form.get('invitee')

    if not inviter or not invitee:
        return "Inviter and Invitee are required!", 400

    # Prevent inviter from inviting self
    if inviter == invitee:
        return "Inviter and Invitee cannot be the same!", 400

    # Check if invitee already invited/rewarded
    if invitee in invited_users:
        return "This user has already been invited and rewarded.", 400

    # Register invitee if new
    if invitee not in blockchain.balances:
        blockchain.balances[invitee] = 0

    # Reward inviter 5 coins
    blockchain.balances[inviter] += 5.0

    # Mark invitee as rewarded to prevent abuse
    invited_users.add(invitee)

    # Optionally, record this invite as a transaction (could be done)
    blockchain.add_transaction("MINER", inviter, 5.0)

    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)
