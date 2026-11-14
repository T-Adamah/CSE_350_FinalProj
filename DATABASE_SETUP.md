# ⚙️ Config Setup for Groupmates

We aren't pushing our actual MySQL passwords to GitHub. Before you run the app, you need to create your own local config file so it connects to your database.

### 1. Create your config file
Duplicate the `config_example.py` file in the main folder and rename the copy to exactly **`config.py`**.

### 2. Add your password
Open `config.py` and replace the placeholder with your own local MySQL root password.

```python
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'YOUR_PASSWORD_HERE', # Put your MySQL password here
    'database': 'qr_attendance'
}
```

### 3. Install Required Packages Using Terminal
Before running the app, you need to install the required Python libraries. Open your terminal and run this command:

```bash
pip install -r requirements.txt