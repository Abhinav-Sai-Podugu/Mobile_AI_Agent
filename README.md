# Mobile AI Agent 🤖📱

An intelligent AI agent that can operate Android mobile applications through natural language instructions. The agent uses vision-language models to understand UI screens and autonomously performs actions like tapping, typing, and scrolling to complete user-specified tasks.

## 🎯 Project Overview

This project implements an AI agent capable of:
- Understanding natural language instructions
- Analyzing mobile UI screens using vision models
- Planning and executing sequences of actions
- Adapting to unexpected UI states and errors
- Extracting and returning relevant information

### Example Tasks
- "Search for Shoes on Amazon under 3000 and add it to cart. Black color Puma."
- "Open Zomato, find biryani near me, and add the top-rated one to cart."
- "Check Ola app for how long it'll take to get a cab to Indiranagar."
- “Search for headphones under ₹1000 on Amazon and check if they are eligible for
Prime.”

## 🏗️ Architecture

### Core Components

1. **MobileAgent** (`mobile_agent.py`) - Main agent class that orchestrates the entire workflow
2. **Configuration Management** (`config.py`) - Handles environment variables and settings
3. **Vision Processing** - Integrates with multiple Hugging Face vision models
4. **Action Execution** - Controls Android device via ADB commands
5. **UI Analysis** - Parses UI dumps and identifies interactive elements

### Agent Flow
```
Natural Language Input → Instruction Parsing → App Launch → 
Screen Capture → Vision Analysis → Action Planning → 
Action Execution → State Verification → Result Extraction
```

## 🔄 Detailed Workflow

### Step-by-Step Agent Process

```mermaid
graph TD
    A[User Input: Natural Language] --> B[Initialize MobileAgent]
    B --> C[Parse Instruction & Extract App Name]
    C --> D[Connect to Android Device via ADB]
    D --> E[Launch Target App]
    E --> F[Start Execution Loop]
    
    F --> G[Capture Screenshot + UI Dump]
    G --> H[Generate Context-Aware Prompt]
    H --> I[Call Vision Models]
    
    I --> J{Vision Model Success?}
    J -->|Yes| K[Parse Action from Response]
    J -->|No| L[Fallback to UI Dump Analysis]
    
    K --> M[Scale Coordinates if needed]
    L --> N[Find Interactive Elements]
    N --> M
    
    M --> O{Action Valid?}
    O -->|No| P[Use Fallback Actions]
    O -->|Yes| Q[Check for Loops/Repetition]
    
    P --> Q
    Q --> R{Repeated Action?}
    R -->|Yes| S[Try Alternative/Scroll]
    R -->|No| T[Execute Action]
    
    S --> T
    T --> U[Update Action History]
    U --> V[Wait for Screen Update]
    
    V --> W{Task Complete?}
    W -->|No| X{Max Steps Reached?}
    W -->|Yes| Y[Return Success Result]
    
    X -->|No| F
    X -->|Yes| Z[Return Timeout Result]
```

### 1. **Initialization Phase**
```python
# Agent startup and device connection
agent = MobileAgent()
├── Load configuration from .env
├── Initialize vision models list
├── Connect to Android device via ADB
├── Test UIAutomator functionality
└── Create directories for screenshots/UI dumps
```

### 2. **Task Parsing Phase**
```python
agent.run_task("Search for Shoes on Amazon under 3000")
├── Extract app name → "Amazon"
├── Set task context and reset state variables
├── Initialize tracking variables:
│   ├── search_attempted = False
│   ├── search_query_entered = False
│   └── action_history = []
└── Launch target app
```

### 3. **Execution Loop** (Repeats until completion)

#### **3.1 Screen Capture**
```python
capture_screen_and_ui()
├── Take screenshot via ADB screencap
├── Dump UI hierarchy via uiautomator
├── Compress screenshot for API efficiency
├── Calculate coordinate scaling factors
└── Generate screen hash for loop detection
```

#### **3.2 Context-Aware Analysis**
```python
create_enhanced_vision_prompt()
├── Analyze current task progress
├── Generate specific prompts based on state:
│   ├── If not searched yet → "Find search bar"
│   ├── If search not entered → "Find input field" 
│   └── If searching → "Find results/filters"
└── Create focused vision prompt
```

#### **3.3 Vision Processing**
```python
call_huggingface_vision_api()
├── Try primary model: Qwen2.5-VL-32B-Instruct
├── If failed → Try Phi-3.5-vision-instruct
├── If failed → Try Llama-3.2-11B-Vision-Instruct
├── Parse response for action commands
└── Scale coordinates back to device resolution
```

#### **3.4 Fallback Analysis** (if vision fails)
```python
parse_ui_dump()
├── Parse XML UI hierarchy
├── Extract interactive elements
├── Find search-related elements by:
│   ├── Text content matching
│   ├── Resource ID patterns
│   └── Element size/position
├── Score and rank elements by relevance
└── Generate fallback action
```

#### **3.5 Action Decision**
```python
determine_action()
├── Primary: Use vision model response
├── Secondary: Use UI dump analysis
├── Tertiary: Use predefined fallback actions
└── Apply coordinate scaling and validation
```

#### **3.6 Loop Prevention**
```python
check_for_loops()
├── Compare screen hashes (detect UI loops)
├── Track action history (detect repeated taps)
├── Count repeated coordinates
└── Trigger alternative strategy if needed
```

#### **3.7 Action Execution**
```python
execute_action(action)
├── TAP(x,y) → adb shell input tap x y
├── TYPE('text') → adb shell input text + ENTER
├── SCROLL → adb shell input swipe
├── Update state variables
└── Wait for screen transition
```

### 4. **State Management**
```python
# Throughout execution, agent tracks:
├── Current step number (1-15)
├── Search progression states
├── Action history for loop detection
├── Screen hashes for UI state comparison
└── Task-specific context variables
```

### 5. **Completion Detection**
```python
# Task ends when:
├── "TASK_COMPLETE" action received
├── Maximum steps (15) reached
├── Successful result extracted
└── Unrecoverable error encountered
```

### 6. **Error Recovery Mechanisms**

#### **Vision API Failures**
- Automatic fallback through 3 different models
- UI dump analysis as backup perception method
- Predefined fallback actions if all else fails

#### **ADB Command Failures**
- Retry mechanisms with exponential backoff
- Alternative command strategies
- Graceful degradation with warnings

#### **UI State Issues**
- Loop detection and alternative path finding
- Dynamic prompt adjustment based on progress
- Screen hash comparison for stuck states

#### **App-Specific Handling**
- Custom app launch sequences
- App-specific element identification
- Package name mapping for different apps

## 🔧 Features

### ✅ Implemented
- **Multi-Model Vision Support**: Uses Qwen2.5-VL, Phi-3.5-vision, and Llama-3.2-Vision models
- **Robust Action Execution**: TAP, TYPE, SCROLL operations with coordinate scaling
- **Loop Detection**: Prevents infinite loops and repeated actions
- **Fallback Mechanisms**: UI dump analysis when vision models fail
- **Error Recovery**: Automatic retries and alternative strategies
- **App Auto-Launch**: Supports popular apps (Amazon, Flipkart, Zomato, Ola, Blinkit)
- **Screenshot Compression**: Optimized image processing for API calls

### 🚀 Advanced Capabilities
- **Coordinate Scaling**: Automatically scales coordinates from compressed images
- **Search Element Detection**: Smart identification of search bars and input fields
- **State Management**: Tracks task progress and search attempts
- **Dynamic Prompting**: Context-aware prompts based on task progression

## 📦 Installation Guide

### Prerequisites
- Python 3.8+
- Android device with USB debugging enabled OR Android emulator
- ADB (Android Debug Bridge) installed and configured
- Hugging Face API key

### Setup Instructions

1. **Clone the repository**
   ```bash
   git clone https://github.com/Abhinav-Sai-Podugu/Mobile_AI_Agent.git
   cd Mobile_AI_Agent
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Install ADB**
   - **Windows**: Download from [Android Developer Tools](https://developer.android.com/studio/command-line/adb)
   - **macOS**: `brew install android-platform-tools`
   - **Linux**: `sudo apt-get install android-tools-adb`

4. **Configure environment**
   ```bash
   cp .env.template .env
   ```
   
   Edit `.env` file with your settings:
   ```env
   HF_API_KEY=your_hugging_face_api_key_here
   ANDROID_DEVICE_ID=auto-detect
   MAX_STEPS=15
   MAX_REPEATED_ACTIONS=2
   SCREENSHOT_QUALITY=85
   DEBUG_MODE=false
   ```

5. **Connect Android device**
   ```bash
   # Enable USB debugging on your Android device
   adb devices  # Should show your connected device
   ```

## 🚀 Usage

### Basic Usage
```python
from mobile_agent import MobileAgent

# Initialize the agent
agent = MobileAgent()

# Execute a task
result = agent.run_task("Search for headphones under ₹1000 on Amazon and check if they are eligible for
Prime.")

print(result)
```

### Command Line
```bash
python main.py
```

### Configuration Options

The agent can be customized through environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `HF_API_KEY` | Required | Hugging Face API key |
| `MAX_STEPS` | 15 | Maximum steps per task |
| `MAX_REPEATED_ACTIONS` | 2 | Repeated action threshold |
| `SCREENSHOT_QUALITY` | 85 | JPEG compression quality |
| `VISION_MODELS` | Multiple | Comma-separated list of vision models |
| `DEBUG_MODE` | false | Enable debug logging |

## 🧠 Technical Implementation

### Vision Processing
- **Primary Models**: Qwen2.5-VL-32B, Phi-3.5-vision, Llama-3.2-11B-Vision
- **Image Optimization**: Automatic compression and scaling for API efficiency
- **Fallback Strategy**: Multiple model attempts with graceful degradation

### Action Execution
```python
# Supported actions
TAP (x,y)                    # Tap at coordinates
TYPE 'search query'          # Input text
SCROLL down/up              # Scroll screen
TASK_COMPLETE: message      # Mark completion
```

### Loop Prevention
- **Action History Tracking**: Monitors repeated coordinate taps
- **Screen Hash Comparison**: Detects UI state loops
- **Smart Recovery**: Automatic scrolling when stuck

### Error Handling
- **Vision API Failures**: Automatic model fallback
- **ADB Command Errors**: Retry mechanisms with timeouts
- **UI State Changes**: Adaptive prompt generation

## 📱 Supported Apps

| App | Package Name |
|-----|--------------|
| Amazon | `in.amazon.mShop.android.shopping` |
| Flipkart | `com.flipkart.android` |
| Zomato | `com.application.zomata` |
| Ola | `com.olacabs.customer` |
| Blinkit | `com.grofers.customerapp` |

## 🔍 Example Workflows

### E-commerce Search
```python
agent = MobileAgent()
result = agent.run_task("Search for wireless earbuds under 2000 on Amazon")
# Agent will: Open Amazon → Find search → Type query → Navigate results
```

### Food Delivery
```python
result = agent.run_task("Order biryani from Zomato for delivery to Koramangala")
# Agent will: Open Zomato → Set location → Search food → Add to cart
```

## 📊 Performance Metrics

- **Average Task Completion**: 8-12 steps
- **Success Rate**: ~85% for supported apps
- **Vision Model Response Time**: 2-5 seconds
- **Action Execution Time**: 1-2 seconds per step

## 🐛 Troubleshooting

### Common Issues

1. **"No Android devices found"**
   - Ensure USB debugging is enabled
   - Check `adb devices` output
   - Try different USB ports/cables

2. **"HF_API_KEY not found"**
   - Verify `.env` file exists and contains valid API key
   - Check Hugging Face API key permissions

3. **Vision API timeouts**
   - Check internet connection
   - Verify API key quota limits
   - Try reducing screenshot quality

4. **App launch failures**
   - Ensure app is installed on device
   - Check package names in `mobile_agent.py`
   - Verify app permissions

### Debug Mode
Enable detailed logging:
```bash
echo "DEBUG_MODE=true" >> .env
```

## 🚧 Limitations

- **App-Specific**: Optimized for supported apps
- **Network Dependency**: Requires stable internet for vision APIs
- **Language Support**: Currently optimized for English interfaces
- **Login Requirements**: Cannot handle authentication flows

## 🔮 Future Enhancements

- [ ] Multi-language support
- [ ] OCR fallback integration
- [ ] Custom app training capability
- [ ] Voice instruction input
- [ ] Batch task processing
- [ ] Performance analytics dashboard
- [ ] iOS support via Appium

## 📄 Project Structure

```
Mobile_AI_Agent/
├── main.py              # Entry point
├── mobile_agent.py      # Core agent implementation
├── config.py            # Configuration management
├── requirements.txt     # Dependencies
├── .env.template        # Environment template
├── .gitignore           # Git ignore rules
├── screenshots/         # Captured screenshots
├── ui_dumps/            # UI hierarchy dumps
└── README.md            # This file
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request


## 🙏 Acknowledgments

- Hugging Face for vision model APIs
- Android team for ADB tools
- Open source vision-language model communities
- Quash team for the inspiring assignment

---

**Note**: This is a research/educational project. Always ensure you comply with app terms of service and local regulations when using automation tools.