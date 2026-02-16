# Google Autocomplete Complaint Automation

A Python automation tool using Playwright to report inappropriate autocomplete suggestions on Google Search. This project demonstrates browser automation with human-like behavior simulation.

## Warning

This tool is provided **for educational purposes only**. Automated submission of complaints may violate Google's Terms of Service. Use at your own risk and discretion.

## Features

- **Headless Browser Automation**: Uses Playwright for Chrome automation
- **Human-like Behavior**: Simulates natural mouse movements and random delays
- **Robust Error Handling**: Continues processing even when individual attempts fail
- **Configurable Settings**: Customizable browser settings, viewport, locale
- **Trace Support**: Optional Playwright trace recording for debugging
- **Detailed Logging**: Comprehensive logging with timestamps and execution details

## Prerequisites

- Python 3.7 or higher
- Google Chrome (installed automatically by Playwright)

## Installation

1. Clone the repository:
```bash
git clone https://github.com/stukenov/google-autocomplete-complaint.git
cd google-autocomplete-complaint
```

2. Install dependencies:
```bash
pip install playwright
playwright install chromium
```

## Usage

### Basic Usage

Run with default settings:
```bash
python main.py
```

### Command Line Arguments

```bash
python main.py [--query "search query"] [--headless] [--log-level DEBUG]
```

Options:
- `--query` - The search query to process (default: configured in code)
- `--headless` - Run browser in headless mode (default: True)
- `--log-level` - Set logging level: DEBUG, INFO, WARNING, ERROR (default: INFO)

### Configuration

Edit the configuration in `main.py`:

```python
@dataclass
class BrowserConfig:
    headless: bool = True              # Run without showing browser
    viewport_width: int = 1366         # Browser window width
    viewport_height: int = 900         # Browser window height
    timezone_id: str = "Asia/Almaty"   # Browser timezone
    locale: str = "ru-RU"              # Browser locale
    enable_trace: bool = False         # Enable Playwright trace
    trace_output: Path = Path("trace.zip")
```

## How It Works

The script performs the following steps:

1. **Initialize Browser**: Launches Chromium with configured settings
2. **Navigate to Google**: Opens Google search page
3. **Enter Query**: Types the search query into the search box
4. **Wait for Suggestions**: Waits for autocomplete dropdown to appear
5. **Locate Complaint Button**: Finds "Report inappropriate predictions" link
6. **Select Suggestion**: Identifies and selects the target suggestion
7. **Choose Category**: Selects complaint category (e.g., "Harassment")
8. **Submit Complaint**: Fills and submits the complaint form
9. **Verify Success**: Checks for confirmation message

## Human-like Behavior Simulation

The tool includes several features to mimic human interaction:

- **Random Delays**: Pauses between 40-120ms between actions
- **Mouse Jitter**: Small random mouse movements around target elements
- **Natural Scrolling**: Scrolls elements into view before interaction
- **Variable Click Positions**: Clicks at random positions within element bounds
- **Multiple Fallback Strategies**: Tries natural click, force click, then JS click

## Error Handling

The script includes robust error handling:
- Continues execution even if individual steps fail
- Provides detailed logging of all actions and errors
- Offers multiple fallback strategies for clicking elements
- Captures screenshots on failures (when trace is enabled)

## Logging

Detailed logging output includes:
- Timestamp for each action
- Function names and parameters
- Execution duration in milliseconds
- Element visibility and bounding box information
- Error traces with stack information

Set log level via command line:
```bash
python main.py --log-level DEBUG  # Maximum verbosity
python main.py --log-level INFO   # Normal verbosity
```

## Debugging

Enable trace recording for debugging:

```python
config = BrowserConfig(enable_trace=True)
```

This creates a `trace.zip` file that can be viewed using:
```bash
playwright show-trace trace.zip
```

## Project Structure

```
.
├── main.py              # Main automation script
├── run_main_forever.ps1 # PowerShell script for continuous running
├── requirements.txt     # Python dependencies (if created)
├── *.png                # Screenshot files (category, close, final, etc.)
└── trace/               # Trace directory (when enabled)
```

## Requirements

- playwright>=1.40.0

Install with:
```bash
pip install playwright
playwright install
```

## Technical Details

### Browser Configuration
- User Agent: Chrome 126 on Windows 10
- Accept-Language: Russian with English fallback
- Security headers: Sec-CH-UA headers for Chrome
- Viewport: 1366x900 pixels

### XPath Selectors
The script uses XPath selectors for element location. These may need updates if Google changes their page structure.

### Decorators
- `@log_step`: Automatically logs function execution with timing and error handling
- `@dataclass`: Used for configuration management

## Limitations

- **Page Structure Changes**: Google may update their page structure, breaking selectors
- **Rate Limiting**: Google may detect and block automated requests
- **CAPTCHA**: May require manual intervention for CAPTCHA solving
- **Language-specific**: Currently configured for Russian locale

## Troubleshooting

1. **Element Not Found**: Google may have changed their page structure. Check XPath selectors.
2. **Timeout Errors**: Increase timeout values or check internet connection.
3. **Browser Not Found**: Run `playwright install chromium`
4. **Rate Limited**: Add longer delays between requests or use different IP

## Legal and Ethical Considerations

- This tool automates interaction with Google's services
- Review Google's Terms of Service before use
- Consider the ethical implications of automated complaint submissions
- The author assumes no liability for misuse of this tool

## License

MIT License - Copyright (c) 2025 Saken Tukenov

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## Disclaimer

This software is provided "as is" without warranty of any kind. Use responsibly and at your own risk.
