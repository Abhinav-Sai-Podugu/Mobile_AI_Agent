#!/usr/bin/env python3
"""
Configuration loader for Mobile AI Agent
Loads environment variables from .env file
"""

import os
from typing import List, Optional


def load_env_file(env_path: str = '.env') -> None:
    """Load environment variables from .env file"""
    if not os.path.exists(env_path):
        print(f"⚠️  No {env_path} file found. Using default configuration.")
        return

    try:
        with open(env_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key.strip()] = value.strip()
        print(f"✅ Loaded configuration from {env_path}")
    except Exception as e:
        print(f"⚠️  Error loading {env_path}: {e}")


class Config:
    """Configuration class for Mobile AI Agent"""

    def __init__(self):
        # Load .env file first
        load_env_file()

        # Hugging Face API
        self.hf_api_key = os.getenv('HF_API_KEY', '')
        if not self.hf_api_key:
            raise ValueError("HF_API_KEY not found in environment variables. Please set it in .env file.")

        # Device Configuration
        self.android_device_id = os.getenv('ANDROID_DEVICE_ID', None)

        # Agent Configuration
        self.max_steps = int(os.getenv('MAX_STEPS', '15'))
        self.max_repeated_actions = int(os.getenv('MAX_REPEATED_ACTIONS', '2'))
        self.screenshot_quality = int(os.getenv('SCREENSHOT_QUALITY', '85'))

        # Vision Models
        default_models = "Qwen/Qwen2.5-VL-32B-Instruct,microsoft/Phi-3.5-vision-instruct,meta-llama/Llama-3.2-11B-Vision-Instruct"
        models_str = os.getenv('VISION_MODELS', default_models)
        self.vision_models = [model.strip() for model in models_str.split(',')]

        # Debug Mode
        self.debug_mode = os.getenv('DEBUG_MODE', 'false').lower() == 'true'

        # Directories
        self.screenshots_dir = "screenshots"
        self.ui_dumps_dir = "ui_dumps"

    def validate(self) -> bool:
        """Validate configuration"""
        if not self.hf_api_key or self.hf_api_key == 'your_hugging_face_api_key_here':
            print("❌ Invalid HF_API_KEY. Please update your .env file with a valid Hugging Face API key.")
            return False

        if self.max_steps < 1 or self.max_steps > 50:
            print("❌ MAX_STEPS should be between 1 and 50")
            return False

        if not self.vision_models:
            print("❌ No vision models configured")
            return False

        print("✅ Configuration validated successfully")
        return True

    def print_config(self) -> None:
        """Print current configuration (hiding sensitive data)"""
        print("\n🔧 Current Configuration:")
        print(f"   HF API Key: {'✅ Set' if self.hf_api_key else '❌ Missing'}")
        print(f"   Device ID: {self.android_device_id or 'Auto-detect'}")
        print(f"   Max Steps: {self.max_steps}")
        print(f"   Max Repeated Actions: {self.max_repeated_actions}")
        print(f"   Screenshot Quality: {self.screenshot_quality}")
        print(f"   Vision Models: {len(self.vision_models)} configured")
        print(f"   Debug Mode: {self.debug_mode}")
        print(f"   Screenshots Dir: {self.screenshots_dir}")
        print(f"   UI Dumps Dir: {self.ui_dumps_dir}")


# Global config instance
config = None


def get_config() -> Config:
    """Get global configuration instance"""
    global config
    if config is None:
        config = Config()
        if not config.validate():
            raise ValueError("Configuration validation failed")
    return config