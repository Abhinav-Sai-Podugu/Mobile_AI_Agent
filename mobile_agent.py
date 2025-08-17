import base64
import requests
import subprocess
import time
import json
import os
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Tuple, Optional
from PIL import Image
import io
import hashlib
from config import get_config


class MobileAgent:
    def __init__(self):
        self.config = get_config()

        # Hugging Face API Configuration
        self.hf_api_key = self.config.hf_api_key
        self.hf_api_url = "https://router.huggingface.co/v1/chat/completions"

        # Vision models to try (in order of preference)
        self.vision_models = [
            "Qwen/Qwen2.5-VL-32B-Instruct",
            "microsoft/Phi-3.5-vision-instruct",
            "meta-llama/Llama-3.2-11B-Vision-Instruct"
        ]

        # Agent state
        self.device_id = None
        self.current_step = 0
        self.max_steps = 25
        self.screenshots_dir = "screenshots"
        self.ui_dumps_dir = "ui_dumps"

        # Loop detection
        self.action_history = []
        self.screen_hashes = []
        self.max_repeated_actions = 2

        # Task context
        self.current_task = ""
        self.search_attempted = False
        self.search_query_entered = False

        # Create directories
        os.makedirs(self.screenshots_dir, exist_ok=True)
        os.makedirs(self.ui_dumps_dir, exist_ok=True)

        # Initialize device connection
        self._connect_device()

    def _connect_device(self):
        """Connect to Android device via ADB"""
        try:
            result = subprocess.run(['adb', 'devices'], capture_output=True, text=True, check=True)
            devices = [line.split()[0] for line in result.stdout.strip().split('\n')[1:]
                       if line.strip() and 'device' in line]

            if not devices:
                raise Exception("No Android devices found. Please connect your device.")

            self.device_id = devices[0]
            print(f"✅ Connected to device: {self.device_id}")

            # Test UIAutomator
            self._test_uiautomator()

        except subprocess.CalledProcessError as e:
            raise Exception(f"ADB connection failed: {e}")

    def _test_uiautomator(self):
        """Test if UIAutomator is working"""
        try:
            result = self._execute_adb_command(['shell', 'uiautomator', 'dump', '/sdcard/ui_test.xml'])
            if 'UI hierchary dumped' in result or 'dumped' in result.lower():
                print("✅ UIAutomator working")
            else:
                print("⚠️ UIAutomator may not be working properly")
        except:
            print("⚠️ UIAutomator test failed")

    def _execute_adb_command(self, command: List[str], timeout: int = 15) -> str:
        """Execute ADB command and return output"""
        try:
            full_command = ['adb', '-s', self.device_id] + command
            result = subprocess.run(full_command, capture_output=True, text=True,
                                    check=True, timeout=timeout)
            return result.stdout.strip()
        except subprocess.TimeoutExpired:
            print(f"⚠️ ADB command timed out: {' '.join(command)}")
            return ""
        except subprocess.CalledProcessError as e:
            # print(f"⚠️ ADB command failed: {' '.join(command)} - {e}")
            return ""

    def _parse_action_from_response(self, response: str, scale_x: float, scale_y: float) -> Optional[str]:
        """Extract clean action from potentially verbose API response and scale coordinates"""
        lines = response.strip().split('\n')

        # Look for lines with our expected action formats
        for line in lines:
            line = line.strip()

            # Skip empty lines and markdown
            if not line or line.startswith('#') or line.startswith('```'):
                continue

            # Look for valid action patterns and scale coordinates
            tap_match = re.search(r'TAP\s*\((\d+),\s*(\d+)\)', line)
            if tap_match:
                orig_x, orig_y = int(tap_match.group(1)), int(tap_match.group(2))
                scaled_x = int(orig_x * scale_x)
                scaled_y = int(orig_y * scale_y)
                # Extract the comment if present
                comment = line.split('#', 1)[1].strip() if '#' in line else "scaled coordinates"
                return f"TAP ({scaled_x},{scaled_y}) # {comment}"

            elif re.search(r"TYPE\s*['\"]", line):
                return line
            elif 'SCROLL' in line.upper():
                return line
            elif 'TASK_COMPLETE' in line.upper():
                return line

        # If no clean action found, try to extract from the full response
        full_response = response.strip()

        # Extract TAP coordinates and scale them
        tap_match = re.search(r'TAP\s*\((\d+),\s*(\d+)\)', full_response)
        if tap_match:
            orig_x, orig_y = int(tap_match.group(1)), int(tap_match.group(2))
            scaled_x = int(orig_x * scale_x)
            scaled_y = int(orig_y * scale_y)
            return f"TAP ({scaled_x},{scaled_y}) # extracted and scaled"

        # Extract TYPE command
        type_match = re.search(r"TYPE\s*['\"]([^'\"]+)['\"]", full_response)
        if type_match:
            return f"TYPE '{type_match.group(1)}' # extracted action"

        # Extract SCROLL
        if 'SCROLL' in full_response.upper():
            return "SCROLL down # extracted action"

        # Extract TASK_COMPLETE
        if 'TASK_COMPLETE' in full_response.upper():
            return "TASK_COMPLETE: extracted from response"

        return None

    def _get_screen_hash(self, image_path: str) -> str:
        """Generate hash for screen to detect loops"""
        try:
            with open(image_path, 'rb') as f:
                return hashlib.md5(f.read()).hexdigest()
        except:
            return ""

    def _is_action_repeated(self, action: str) -> bool:
        """Check if action is being repeated too often"""
        # Extract just the coordinates from action for comparison
        coord_match = re.search(r'TAP\s*\((\d+),\s*(\d+)\)', action)
        if coord_match:
            coords = f"TAP({coord_match.group(1)},{coord_match.group(2)})"
            recent_actions = self.action_history[-4:]  # Check last 4 actions
            return recent_actions.count(coords) >= self.max_repeated_actions
        return False

    def _compress_image(self, image_path: str, max_size: int = 1024, quality: int = 85) -> tuple:
        """Compress image and return base64 encoded JPEG + scale factors"""
        try:
            # Load and convert image
            img = Image.open(image_path)
            original_size = img.size  # (width, height)
            img = img.convert("RGB")  # Ensure JPEG-compatible

            # Resize proportionally if too big
            img.thumbnail((max_size, max_size), Image.LANCZOS)
            compressed_size = img.size  # (width, height)

            # Calculate scale factors for coordinate conversion
            scale_x = original_size[0] / compressed_size[0] if compressed_size[0] > 0 else 1.0
            scale_y = original_size[1] / compressed_size[1] if compressed_size[1] > 0 else 1.0

            # Save to memory with compression
            buffer = io.BytesIO()
            img.save(buffer, format="JPEG", quality=quality)
            image_base64 = base64.b64encode(buffer.getvalue()).decode("utf-8")

            # print(f"🖼️ Image: {original_size} -> {compressed_size} (scale: {scale_x:.2f}x, {scale_y:.2f}x)")
            return image_base64, scale_x, scale_y

        except Exception as e:
            print(f"⚠️ Image compression failed: {e}")
            return None, 1.0, 1.0

    def call_huggingface_vision_api(self, image_path: str, question: str) -> tuple:
        """Call Hugging Face vision API with enhanced prompts, returns (response, scale_x, scale_y)"""
        if not image_path or not os.path.exists(image_path):
            return None, 1.0, 1.0

        # Compress image and get scale factors
        result = self._compress_image(image_path)
        if result[0] is None:
            return None, 1.0, 1.0

        image_base64, scale_x, scale_y = result

        # Try each model in order
        for model in self.vision_models:
            try:
                headers = {
                    "Authorization": f"Bearer {self.hf_api_key}",
                    "Content-Type": "application/json"
                }

                payload = {
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": question},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}
                                }
                            ]
                        }
                    ],
                    "model": model,
                    "max_tokens": 300,
                    "temperature": 0.2
                }

                # print(f"🤖 Trying Hugging Face model: {model}")
                response = requests.post(self.hf_api_url, headers=headers, json=payload, timeout=35)

                if response.status_code == 200:
                    result_data = response.json()
                    if "choices" in result_data and len(result_data["choices"]) > 0:
                        result = result_data["choices"][0]["message"]["content"]
                        # print(f"🎯 Vision API success with model: {model}")
                        return result.strip(), scale_x, scale_y
                    else:
                        print(f"⚠️ No choices in response from {model}")
                        continue
                else:
                    print(f"⚠️ API error ({model}): {response.status_code} - {response.text}")
                    continue

            except requests.exceptions.Timeout:
                print(f"⚠️ Timeout with model {model}")
                continue
            except Exception as e:
                print(f"⚠️ Exception with model {model}: {e}")
                continue

        print("❌ All Hugging Face vision models failed")
        return None, 1.0, 1.0

    def capture_screen_and_ui(self) -> Tuple[str, str]:
        """Capture both screenshot and UI dump with better error handling"""
        self.current_step += 1
        screenshot_path = f"{self.screenshots_dir}/step_{self.current_step:02d}.png"
        ui_dump_path = f"{self.ui_dumps_dir}/step_{self.current_step:02d}.xml"

        # Capture screenshot with retry
        screenshot_success = False
        for attempt in range(2):
            try:
                # Clear any existing files first
                self._execute_adb_command(['shell', 'rm', '/sdcard/screenshot.png'])
                time.sleep(0.5)

                # Capture screenshot
                result = self._execute_adb_command(['shell', 'screencap', '-p', '/sdcard/screenshot.png'], timeout=10)
                time.sleep(1)

                # Pull screenshot
                pull_result = self._execute_adb_command(['pull', '/sdcard/screenshot.png', screenshot_path], timeout=10)
                time.sleep(0.5)

                # Clean up
                self._execute_adb_command(['shell', 'rm', '/sdcard/screenshot.png'])

                # Verify file exists and is valid
                if os.path.exists(screenshot_path) and os.path.getsize(screenshot_path) > 1000:
                    screenshot_success = True
                    break

            except Exception as e:
                print(f"⚠️ Screenshot attempt {attempt + 1} failed: {e}")
                time.sleep(1)

        # Capture UI dump with retry
        ui_dump_success = False
        for attempt in range(2):
            try:
                # Clear any existing files first
                self._execute_adb_command(['shell', 'rm', '/sdcard/ui_dump.xml'])
                time.sleep(0.5)

                # Dump UI
                dump_result = self._execute_adb_command(['shell', 'uiautomator', 'dump', '/sdcard/ui_dump.xml'],
                                                        timeout=15)
                time.sleep(1)

                # Pull UI dump
                pull_result = self._execute_adb_command(['pull', '/sdcard/ui_dump.xml', ui_dump_path], timeout=10)
                time.sleep(0.5)

                # Clean up
                self._execute_adb_command(['shell', 'rm', '/sdcard/ui_dump.xml'])

                # Verify file exists
                if os.path.exists(ui_dump_path) and os.path.getsize(ui_dump_path) > 100:
                    ui_dump_success = True
                    break

            except Exception as e:
                print(f"⚠️ UI dump attempt {attempt + 1} failed: {e}")
                time.sleep(1)

        print(f"📱 Step {self.current_step}: Screenshot: {screenshot_success}, UI Dump: {ui_dump_success}")

        return (screenshot_path if screenshot_success else None,
                ui_dump_path if ui_dump_success else None)

    def parse_ui_dump(self, ui_dump_path: str) -> List[Dict]:
        """Parse UI dump XML and extract interactive elements"""
        if not ui_dump_path or not os.path.exists(ui_dump_path):
            return []

        try:
            tree = ET.parse(ui_dump_path)
            root = tree.getroot()
            elements = []

            def extract_elements(node, elements):
                attrib = node.attrib
                clickable = attrib.get('clickable', 'false') == 'true'
                scrollable = attrib.get('scrollable', 'false') == 'true'
                text = attrib.get('text', '').strip()
                content_desc = attrib.get('content-desc', '').strip()
                resource_id = attrib.get('resource-id', '').strip()
                class_name = attrib.get('class', '').strip()
                bounds = attrib.get('bounds', '')

                if bounds:
                    try:
                        coords = re.findall(r'\[(\d+),(\d+)\]', bounds)
                        if len(coords) == 2:
                            x1, y1 = map(int, coords[0])
                            x2, y2 = map(int, coords[1])
                            center_x = (x1 + x2) // 2
                            center_y = (y1 + y2) // 2

                            # Add element if it has useful information
                            if (clickable or scrollable or text or content_desc) and center_x > 0 and center_y > 0:
                                elements.append({
                                    'x': center_x,
                                    'y': center_y,
                                    'text': text,
                                    'content_desc': content_desc,
                                    'resource_id': resource_id,
                                    'class': class_name,
                                    'clickable': clickable,
                                    'scrollable': scrollable,
                                    'bounds': bounds,
                                    'width': x2 - x1,
                                    'height': y2 - y1
                                })
                    except:
                        pass

                for child in node:
                    extract_elements(child, elements)

            extract_elements(root, elements)
            return elements

        except Exception as e:
            print(f"⚠️ Error parsing UI dump: {e}")
            return []

    def find_search_elements(self, elements: List[Dict]) -> List[Dict]:
        """Find search-related UI elements specifically"""
        search_elements = []

        for element in elements:
            text_lower = element['text'].lower()
            desc_lower = element['content_desc'].lower()
            resource_lower = element['resource_id'].lower()

            # Combined text for analysis
            all_text = f"{text_lower} {desc_lower} {resource_lower}"

            score = 0

            # High priority search indicators
            if any(keyword in all_text for keyword in ['search', 'find']):
                score += 5

            # EditText fields (likely search boxes)
            if 'edittext' in element['class'].lower():
                score += 4

            # Common search-related resource IDs
            if any(keyword in resource_lower for keyword in ['search', 'query', 'input']):
                score += 3

            # Search icons or buttons
            if any(keyword in all_text for keyword in ['search', 'magnify', 'glass']):
                score += 2

            # Filter out very small elements (likely not search bars)
            if element['width'] > 200 and element['height'] > 30:
                score += 1

            if score > 0:
                element['search_score'] = score
                search_elements.append(element)

        # Sort by search relevance
        search_elements.sort(key=lambda x: x['search_score'], reverse=True)
        return search_elements[:5]

    def create_enhanced_vision_prompt(self, instruction: str, step: int) -> str:
        """Create more specific vision prompts based on task progress"""
        base_task = f"Task: {instruction}\nStep: {step}/15\n\n"

        if not self.search_attempted:
            return base_task + """
CRITICAL: You must respond with ONLY ONE LINE in the exact format shown below.

Find the search bar or search icon on this Flipkart screen.

RESPOND WITH EXACTLY ONE OF THESE:
TAP (x,y) # Search bar
TAP (x,y) # Search icon  
SCROLL down # to find search

Do NOT provide explanations. Only respond with the action line.
"""

        elif not self.search_query_entered:
            return base_task + """
CRITICAL: You must respond with ONLY ONE LINE in the exact format shown below.

Look for a text input field or search box where you can type.

RESPOND WITH EXACTLY ONE OF THESE:
TYPE 'headphones under 1000' # search query
TAP (x,y) # search input field
SCROLL down # to find input

Do NOT provide explanations. Only respond with the action line.
"""

        else:
            return base_task + """
CRITICAL: You must respond with ONLY ONE LINE in the exact format shown below.

Look for headphones search results or filters.

RESPOND WITH EXACTLY ONE OF THESE:
TAP (x,y) # product or filter
SCROLL down # see more results
TASK_COMPLETE: Found headphones under 1000

Do NOT provide explanations. Only respond with the action line.
"""

    def open_app(self, app_name: str) -> bool:
        """Open an app by name"""
        app_packages = {
            'flipkart': 'com.flipkart.android',
            'amazon': 'in.amazon.mShop.android.shopping',
            'blinkit': 'com.grofers.customerapp',
            'zomato': 'com.application.zomata',
            'ola': 'com.olacabs.customer'
        }

        package = app_packages.get(app_name.lower(), app_name)
        print(f"🚀 Opening app: {app_name} ({package})")

        try:
            # Force stop the app first to ensure clean start
            self._execute_adb_command(['shell', 'am', 'force-stop', package])
            time.sleep(2)

            # Launch the app
            result = self._execute_adb_command(['shell', 'monkey', '-p', package, '-c',
                                                'android.intent.category.LAUNCHER', '1'])
            time.sleep(5)  # Wait longer for app to load

            print(f"✅ App launch completed")
            return True
        except Exception as e:
            print(f"❌ Failed to launch app: {e}")
            return False

    def execute_action(self, action_text: str) -> bool:
        """Parse and execute an action with loop detection"""
        # Clean up the action text first
        action_text = action_text.strip()

        # Extract just the action part if there's extra text
        lines = action_text.split('\n')
        for line in lines:
            line = line.strip()
            if re.search(r'TAP\s*\(\d+,\s*\d+\)', line):
                action_text = line
                break
            elif re.search(r"TYPE\s*['\"]", line):
                action_text = line
                break
            elif 'SCROLL' in line.upper():
                action_text = line
                break
            elif 'TASK_COMPLETE' in line.upper():
                action_text = line
                break

        print(f"🎬 Executing: {action_text}")

        # Check for repeated actions
        coord_match = re.search(r'TAP\s*\((\d+),\s*(\d+)\)', action_text)
        if coord_match and self._is_action_repeated(action_text):
            print("🔄 Detected repeated action, trying alternative...")
            # Try scrolling instead of repeating same tap
            self._execute_adb_command(['shell', 'input', 'swipe', '500', '1000', '500', '300'])
            time.sleep(2)
            return False

        # Add to action history for loop detection
        if coord_match:
            coords = f"TAP({coord_match.group(1)},{coord_match.group(2)})"
            self.action_history.append(coords)
            # Keep only last 10 actions
            self.action_history = self.action_history[-10:]

        # Execute TAP
        if coord_match:
            x, y = int(coord_match.group(1)), int(coord_match.group(2))
            self._execute_adb_command(['shell', 'input', 'tap', str(x), str(y)])
            time.sleep(2)
            return False

        # Execute TYPE
        type_match = re.search(r"TYPE\s*['\"]([^'\"]+)['\"]", action_text)
        if type_match:
            text = type_match.group(1)
            # Better text input handling
            escaped_text = text.replace(' ', '%s').replace('&', '\\&').replace('(', '\\(').replace(')', '\\)')
            self._execute_adb_command(['shell', 'input', 'text', escaped_text])
            time.sleep(2)

            # Press enter after typing
            self._execute_adb_command(['shell', 'input', 'keyevent', 'KEYCODE_ENTER'])
            time.sleep(2)

            self.search_query_entered = True
            return False

        # Handle SCROLL
        if 'SCROLL' in action_text.upper():
            if 'up' in action_text.lower():
                self._execute_adb_command(['shell', 'input', 'swipe', '500', '300', '500', '1000'])
            else:  # default down
                self._execute_adb_command(['shell', 'input', 'swipe', '500', '1000', '500', '300'])
            time.sleep(2)
            return False

        # Handle completion
        if 'TASK_COMPLETE' in action_text.upper():
            return True

        return False

    def run_task(self, instruction: str) -> str:
        """Main task execution with enhanced logic"""
        print(f"\n🎯 Starting task: {instruction}")
        print("=" * 60)

        # Reset state
        self.current_step = 0
        self.current_task = instruction
        self.search_attempted = False
        self.search_query_entered = False
        self.action_history = []
        self.screen_hashes = []

        # Extract and open app
        app_name = self._extract_app_name(instruction)
        print(f"📱 Detected app: {app_name}")

        if app_name != "unknown":
            if not self.open_app(app_name):
                return "Failed to open the app"

        # Main execution loop
        task_completed = False
        final_result = ""

        while self.current_step < self.max_steps and not task_completed:
            # Capture both screenshot and UI dump
            screenshot_path, ui_dump_path = self.capture_screen_and_ui()

            # Check for screen loops
            if screenshot_path:
                screen_hash = self._get_screen_hash(screenshot_path)
                if screen_hash in self.screen_hashes[-3:]:  # Same screen 3 times
                    print("🔄 Detected screen loop, trying scroll...")
                    self._execute_adb_command(['shell', 'input', 'swipe', '500', '1000', '500', '300'])
                    time.sleep(2)
                    continue
                self.screen_hashes.append(screen_hash)

            action_to_execute = None

            # Try Hugging Face Vision API first
            if screenshot_path:
                enhanced_prompt = self.create_enhanced_vision_prompt(instruction, self.current_step)
                vision_response, scale_x, scale_y = self.call_huggingface_vision_api(screenshot_path, enhanced_prompt)

                if vision_response:
                    # Extract action and scale coordinates
                    action_to_execute = self._parse_action_from_response(vision_response, scale_x, scale_y)

                    if action_to_execute:
                        # Update search state based on action
                        if 'search' in action_to_execute.lower() and 'TAP' in action_to_execute:
                            self.search_attempted = True
                        elif 'TYPE' in action_to_execute:
                            self.search_query_entered = True

                        print(f"👁️ Agent suggests: {action_to_execute}")

            # Fallback to UI dump analysis
            if not action_to_execute and ui_dump_path:
                print("🔄 Using UI dump analysis as fallback")
                elements = self.parse_ui_dump(ui_dump_path)

                if not self.search_attempted:
                    # Look specifically for search elements
                    search_elements = self.find_search_elements(elements)
                    if search_elements:
                        best_search = search_elements[0]
                        action_to_execute = f"TAP ({best_search['x']},{best_search['y']}) # Search: {best_search['text'] or best_search['content_desc']}"
                        self.search_attempted = True
                        print(f"🔍 Found search element: {action_to_execute}")

                if not action_to_execute and elements:
                    # General fallback
                    for elem in elements[:5]:
                        if elem['clickable'] and elem['width'] > 100:
                            desc = elem['text'] or elem['content_desc'] or 'button'
                            action_to_execute = f"TAP ({elem['x']},{elem['y']}) # {desc[:30]}"
                            break

            # Final fallback
            if not action_to_execute:
                fallback_actions = [
                    "TAP (540,150)",  # Top center
                    "SCROLL down",
                    "TAP (100,300)",  # Left side
                    "TAP (540,400)"  # Center
                ]
                action_to_execute = fallback_actions[self.current_step % len(fallback_actions)]
                print(f"🔄 Using fallback: {action_to_execute}")

            # Execute the action
            task_completed = self.execute_action(action_to_execute)

            # Check for task completion
            if 'TASK_COMPLETE' in action_to_execute:
                match = re.search(r'TASK_COMPLETE:\s*(.+)', action_to_execute)
                final_result = match.group(1) if match else "Task completed successfully"
                break

        if not final_result:
            final_result = f"Task execution completed after {self.current_step} steps. Search attempted: {self.search_attempted}, Query entered: {self.search_query_entered}"

        print(f"\n🎉 Final Result: {final_result}")
        print("=" * 60)
        return final_result

    def _extract_app_name(self, instruction: str) -> str:
        """Extract app name from instruction"""
        instruction_lower = instruction.lower()
        apps = {'flipkart': 'flipkart', 'amazon': 'amazon', 'blinkit': 'blinkit',
                'zomato': 'zomato', 'ola': 'ola'}

        for app in apps:
            if app in instruction_lower:
                return apps[app]
        return 'unknown'


def main():
    """Demo with enhanced error handling"""
    try:
        agent = MobileAgent()
        print("🤖 Enhanced Mobile AI Agent Ready!")
        print("Features: Better Vision Analysis + Loop Detection + UI Fallbacks")

        test_instruction = "Search for headphones under 1000 on Flipkart"
        print(f"\n🧪 Running test: {test_instruction}")

        result = agent.run_task(test_instruction)
        print(f"\n✅ Result: {result}")

    except Exception as e:
        print(f"❌ Agent initialization failed: {e}")


if __name__ == "__main__":
    main()