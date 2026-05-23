# prompt

prompting AI bosch

# Playwright Test Automation Project for ShopHub

This project contains an automated test suite for the ShopHub web application, written in Python using the Pytest and Playwright frameworks.

## Requirements

To run this project, you will need the following software installed on your machine:

1.  **Python** (version 3.9 or newer)
2.  **pip** (Python's package installer, which is usually included with Python)

## Setup Instructions

Follow these steps to set up your local environment and run the tests.

### 1. Clone the Project

First, get the project code onto your local machine.
```bash
# Replace with your actual repository URL
git clone https://github.com/ThongLearnGithub/prompt.git
cd prompt
```

### 2. Create and Activate a Virtual Environment

It is a best practice to use a virtual environment to keep project dependencies isolated.

**On Windows:**
```bash
# Create the virtual environment
python -m venv venv

# Activate it
.\venv\Scripts\activate
```

**On macOS / Linux:**
```bash
# Create the virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate
```
You will know it's active because your command prompt will be prefixed with `(venv)`.

### 3. Install Dependencies

This project's Python dependencies are listed in a `requirements.txt` file.

Now, run the following command in your terminal to install them all at once:

```bash
pip install -r requirements.txt
```

### 4. Install Playwright Browsers
Open PX by BD to run under command

Setup in VSC:
    $env:HTTPS_PROXY="http://localhost:3128"
    $env:NODE_TLS_REJECT_UNAUTHORIZED=0

Playwright needs to download its own versions of the web browsers it uses for testing. This is a one-time command.

```bash
playwright install
```
This will download Chromium, Firefox, and WebKit.

## Project Structure
The project is organized into the following folders:

    scrape/

Contains scripts used for discovering pages and elements on the application. The output of these scripts are CSV files.

    testcase/

Contains the test case definitions for each User Story (US), written in CSV format.

    script/

Contains the main Pytest test scripts (.py files) for each User Story (US01–US08) and any associated test data files.

## Running the Tests

Once the setup is complete, you can run the tests using the `pytest` command.

### To Run a Specific Test File with Options
This is the command you have been using. It's great for debugging.

```bash
# This runs the US03 test file in headed mode with verbose output
pytest US03_test_run.py -v --headed
```
*   `-v`: Enables "verbose" mode, which gives more detailed output.
*   `--headed`: Runs the tests in a visible browser window so you can watch them execute, instead of in the background ("headless").

### User Stories US05–US08

| US | Feature | Test file | Data file |
|----|---------|-----------|-----------|
| US05 | Shopping Cart | `US05_test_run.py` | `US05_test_data.csv` |
| US06 | Checkout | `US06_test_run.py` | `US06_test_data.csv` |
| US07 | My Orders | `US07_test_run.py` | `US07_test_data.csv` |
| US08 | Access Control | `US08_test_run.py` | `US08_test_data.csv` |

```bash
cd script
pytest US05_test_run.py -v --headed
pytest US06_test_run.py -v --headed
pytest US07_test_run.py -v --headed
pytest US08_test_run.py -v --headed
```

**Notes:**
- US07 AC2–AC4 (Confirmed/Shipped/Delivered) are skipped — they need admin to change order status.
- US08 AC4–AC5 (Admin/Staff) are skipped — no admin credentials in the public ShopHub app.
- Scrape helpers for US05–US08: `scrape_product_cart_flow.py`, `scrape_orders_page.py`, `scrape_guest_access.py` (US06 reuses `checkout_flow_elements.csv`).
