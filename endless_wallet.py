import asyncio
import random
import string
import re
from patchright.async_api import Page
import config

# Generates a random secure password
def generate_password(length=config.PASSWORD_LENGTH):
    chars = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(random.choice(chars) for _ in range(length))

async def register_endless_wallet(context, page: Page):
    """
    Orchestrates the registration process:
    1. Triggers wallet connection on Goldust.
    2. Handles the Endless Wallet popup/extension window.
    3. Creates wallet, backs up mnemonic, verifies it.
    4. Exports private key.
    Returns: (address, mnemonic_str, private_key)
    """
    try:
        # 1. Navigate to Goldust first
        print("Navigating to Goldust...")
        await page.goto("https://www.goldust.io/", timeout=config.DEFAULT_TIMEOUT)
        await page.wait_for_load_state("domcontentloaded")
        
        # 2. Clear ALL site data using CDP (Chrome DevTools Protocol) - more reliable
        print("Clearing ALL site data via CDP...")
        
        # Get CDP session
        cdp = await context.new_cdp_session(page)
        
        # Clear storage for both domains
        origins_to_clear = [
            "https://www.goldust.io",
            "https://goldust.io",
            "https://wallet.endless.link"
        ]
        
        for origin in origins_to_clear:
            try:
                await cdp.send("Storage.clearDataForOrigin", {
                    "origin": origin,
                    "storageTypes": "all"
                })
                print(f"Cleared data for {origin}")
            except Exception as e:
                print(f"Could not clear {origin}: {e}")
        
        await cdp.detach()
        
        print("Reloading page...")
        await page.reload()
        await page.wait_for_load_state("domcontentloaded")
        
        # 3. Wait for page hydration
        print("Waiting for page hydration (5s)...")
        await asyncio.sleep(5)

        print("Clicking 'Connect Wallet'...")
        # Use JS click which is more reliable for weird React/overlay situations
        try:
             # Find specific button or the text wrapper
             # Trying a broader strategy: find the element with text, then find its clickable ancestor if needed
             connect_btn = page.locator("text=Connect Wallet").first
             await connect_btn.wait_for(state="visible", timeout=config.DEFAULT_TIMEOUT)
             
             # JS Click
             print("Dispatching JS click on Connect Wallet...")
             await connect_btn.evaluate("el => el.click()")
        except Exception as e:
             print(f"Failed to click Connect Wallet: {e}")

        print("Selecting 'Endless'...")
        # Wait for the modal appearing
        try:
            # Wait for modal content
            await page.wait_for_selector("text=Endless", timeout=10000)
            
            # Find the clickable tile/button for Endless
            # User provided HTML: <button ...><p>Endless</p></button>
            # Targeting the BUTTON specifically is safer than the text node.
            endless_btn = page.locator("button:has-text('Endless')").first
            await endless_btn.wait_for(state="visible", timeout=config.DEFAULT_TIMEOUT)
            print("Found 'Endless' button.")
            
            # JS Click on Endless
            print("Dispatching JS click on Endless button...")
            await endless_btn.evaluate("el => el.click()")
            
        except Exception as e:
            print(f"Could not interact with 'Endless' button: {e}")
            raise e
        
        # Prepare to catch the popup (extension window)
        print("Waiting for popup (polling pages)...")
        
        # Snapshot existing pages
        initial_pages = len(context.pages)
        
        # Poll for new page
        wallet_page = None
        for i in range(20): # Wait up to 20 seconds
            await asyncio.sleep(1)
            current_pages = context.pages
            print(f"Polling... Open pages: {len(current_pages)}")
            
            # Check for new page count
            if len(current_pages) > initial_pages:
                # Find the new page (usually the last one)
                # But let's check titles to be sure which one is the wallet
                for p in current_pages:
                    try:
                        title = await p.title()
                        print(f"Page Title: {title} | URL: {p.url}")
                        if "Endless" in title or "Wallet" in title or "extension" in p.url:
                             wallet_page = p
                             break
                    except:
                        pass
                
                if wallet_page:
                    print(f"Found Wallet Page: {await wallet_page.title()}")
                    break
        
        if not wallet_page:
             print("New page not detected via count. Checking content of main page for iframes/modals...")
             # Check main page again
             try:
                 # Check for iframe with wallet
                 frames = page.frames
                 for frame in frames:
                     print(f"Frame: {frame.url}")
                     if "endless" in frame.url:
                         print("Found Endless Wallet iframe!")
                         wallet_page = frame # Treat frame as page-like object
                         break
             except Exception as e:
                 print(f"Error checking frames: {e}")

        if not wallet_page:
             # Last ditch: maybe it IS the main page redirecting?
             if "wallet" in page.url or await page.locator("text=Welcome to wallet").count() > 0:
                  print("Main page seems to be the wallet.")
                  wallet_page = page
             else:
                  raise Exception("Wallet popup/iframe did not open after clicking.")

        # If it is a Frame, it doesn't have wait_for_load_state in the same way sometimes, but usually yes.
        try:
            await wallet_page.wait_for_load_state("domcontentloaded")
        except:
            pass # Frames might behave differently
            
        print("Endless Wallet interaction target acquired.")
        
        # --- Inside Wallet Page ---
        
        password = generate_password()
        print(f"Generated password: {password}")

        # 5. Set Password
        print("Setting password...")
        await wallet_page.wait_for_selector("input[type='password']", timeout=config.DEFAULT_TIMEOUT)
        await wallet_page.fill("input[placeholder*='password']", password) # Adjust selector if needed
        # Assuming the button says "Set Password" or similar
        await wallet_page.click("button:has-text('Set Password')")

        # 6. Verify Password
        print("Verifying password...")
        await wallet_page.wait_for_selector("text=Verify Password", timeout=config.DEFAULT_TIMEOUT)
        await wallet_page.fill("input[type='password']", password)
        await wallet_page.click("button:has-text('Verify Password')")

        # 7. Click Wallet Icon (SVG)
        print("Clicking Wallet Icon (Create)...")
        try:
           # Wait for the "Welcome" screen
           await wallet_page.wait_for_selector("text=Welcome to wallet", timeout=10000)
           
           # Target specific SVG provided by user
           # Path starts with M3.85181
           svg_start = "M3.85181" 
           # XPath to find the path element
           icon_locator = wallet_page.locator(f"//*[local-name()='path' and starts-with(@d, '{svg_start}')]").first
           
           # Wait for it
           await icon_locator.wait_for(state="visible", timeout=config.DEFAULT_TIMEOUT)
           print("Found specific Wallet SVG icon.")
           
           # Click it (force=True to bypass potential pointer-events:none on path)
           # Or click parent if path is not interactive. 
           # Better: evaluate click on the closest clickable parent or the element itself.
           # Let's try force click on the element first, usually bubbles up in Playwright unless trapped.
           await icon_locator.click(force=True)
           print("Clicked Wallet SVG.")
           
        except Exception as e:
           print(f"Error using SVG selector: {e}")
           print("Attempting fallback (not Google/Apple)...")
           # Fallback logic: click non-social button
           try:
               btns = await wallet_page.locator("button").all()
               for btn in btns:
                   txt = await btn.inner_text()
                   if "Google" not in txt and "Apple" not in txt:
                       await btn.click()
                       print(f"Clicked fallback button: {txt}")
                       break
           except:
               pass


        # 8. Backup Now
        print("Clicking 'Backup Now'...")
        await wallet_page.click("button:has-text('Backup Now')")
        
        # 9. Backup Mnemonics
        print("Extracting mnemonics...")
        await wallet_page.wait_for_selector("text=Backup Mnemonics", timeout=config.DEFAULT_TIMEOUT)
        
        # Reveal mnemonics
        try:
            await wallet_page.click("text=Click here to display", timeout=5000)
        except:
            print("Mnemonics might already be visible or selector mismatch.")

        await asyncio.sleep(1) # Wait for animation
        
        # Extract text content from the mnemonic grid area
        # We assume the body contains the text.
        page_text = await wallet_page.inner_text("body")
        
        # Parse mnemonics: Look for patterns like "1 word 2 word" or just lines.
        # Screenshot shows: 
        # 1      2      3
        # sense  jaguar own
        # ...
        # Simple approach: Find all words in the page text that are likely mnemonics (lowercase, alpha).
        # And align them with numbers if possible. 
        # Better: use regex to find "digit\nword" or "digit word".
        
        # Normalize text
        normalized_text = re.sub(r'\s+', ' ', page_text)
        
        # Regex to find "1 word" ... "12 word"
        # Adjust regex based on actual DOM structure. 
        # Assuming order is 1..12.
        mnemonics = {}
        found_words = []
        
        # Try to find words associated with numbers 1-12
        # This is heuristics. 
        # Alternative: select all DIVs, filter for ones that match a dictionary or are non-structural.
        # Let's try to match "\d+\s+([a-z]+)"
        matches = re.findall(r'\b(\d{1,2})\s+([a-z]+)\b', page_text)
        if len(matches) >= 12:
            for num_str, word in matches:
                mnemonics[int(num_str)] = word
                if int(num_str) <= 12:
                    found_words.append(word) # Just for debug
        
        if len(mnemonics) < 12:
             print("Warning: Could not parse all 12 mnemonics cleanly. Check Text content.")
             print(f"Page Text Sample: {page_text[:500]}")
             # Fallback: User might need to inspect manually if this fails.
             # We proceed with what we have.
        
        mnemonic_str = " ".join([mnemonics.get(i, "") for i in range(1, 13)])
        print(f"Extracted Mnemonic: {mnemonic_str}")

        await wallet_page.click("button:has-text('Next')")
        
        # 10. Verify The Mnemonic
        print("Verifying mnemonics...")
        # Wait for the questions to load
        await wallet_page.wait_for_selector("text=The", timeout=config.DEFAULT_TIMEOUT)
        
        # Strategy:
        # 1. Find all question text elements ("The 7th mnemonic")
        # 2. Extract the index.
        # 3. Find the element with the correct word and click it.
        
        # Get all paragraphs that might be questions
        ps = await wallet_page.locator("p").all()
        
        # Filter for questions
        for p in ps:
            text = await p.inner_text()
            match = re.search(r"The (\d+)(?:st|nd|rd|th) mnemonic", text)
            if match:
                index = int(match.group(1))
                target_word = mnemonics.get(index)
                
                print(f"Question found: '{text}' -> Index {index} -> Word '{target_word}'")
                
                if target_word:
                    # Click the option with this word.
                    # User provided: <div ...>word</div> next to <input type=radio>
                    # We can target the div by text. Exact match is best.
                    
                    # Try exact text match first
                    option = wallet_page.locator(f"div:text-is('{target_word}')").first
                    if await option.count() == 0:
                        # Fallback to contains
                        option = wallet_page.locator(f"div:has-text('{target_word}')").first
                    
                    await option.wait_for(state="visible", timeout=5000)
                    await option.click(force=True)
                    print(f"Clicked option for '{target_word}'")
                    await asyncio.sleep(0.5)
                else:
                    print(f"ERROR: Could not find word for index {index} in saved mnemonics!")


        # Assuming auto-advance or a "Verify" / "Confirm" / "Next" button appears?
        # Screenshot doesn't show a bottom button, maybe it appears after selection?
        # Or maybe it's "Next" from before?
        # Let's try to click "Next" or "Verify" if it exists.
        try:
            await wallet_page.click("button:has-text('Next')", timeout=3000)
        except:
             try:
                 await wallet_page.click("button:has-text('Verify')", timeout=3000)
             except:
                 pass # Maybe auto-avanced

        # 11. Success - Get Address
        print("Waiting for wallet main screen...")
        # Wait for any common wallet indicator
        try:
            # Check for Receive/Send buttons or Balance
            await wallet_page.wait_for_selector("text=Receive", timeout=config.DEFAULT_TIMEOUT) # "Receive" is very standard
            print("Wallet main screen detected.")
        except:
             print("Could not find 'Receive' text. Checking for 'Send' or other indicators...")
             try:
                 await wallet_page.wait_for_selector("text=Send", timeout=5000)
             except:
                 # Last resort dump
                 # body = await wallet_page.inner_text("body")
                 # print(f"Main screen text: {body[:100]}")
                 pass

        # Get Address via copy button
        print("Getting Wallet Address...")
        address = None
        
        try:
            # First, try to find the truncated address text and click to copy
            address_info = await wallet_page.evaluate("""
                () => {
                    const paths = document.querySelectorAll('path');
                    for (const path of paths) {
                        const d = path.getAttribute('d');
                        if (d && d.startsWith('M2.88701')) {
                            // Found copy icon, get the address text from sibling element
                            const parent = path.closest('div');
                            if (parent) {
                                // Find the text element (p tag) with truncated address
                                const textEl = parent.querySelector('p');
                                const truncated = textEl ? textEl.textContent : null;
                                
                                // Click to copy
                                parent.click();
                                
                                return { truncated, clicked: true };
                            }
                        }
                    }
                    return { truncated: null, clicked: false };
                }
            """)
            
            if address_info.get('clicked'):
                print(f"Clicked copy, truncated: {address_info.get('truncated')}")
                await asyncio.sleep(0.5)
                
                # Try to read clipboard via CDP
                try:
                    cdp = await context.new_cdp_session(wallet_page)
                    # Use execCommand to paste into a temporary element
                    address = await wallet_page.evaluate("""
                        async () => {
                            const el = document.createElement('textarea');
                            document.body.appendChild(el);
                            el.focus();
                            document.execCommand('paste');
                            const text = el.value;
                            el.remove();
                            return text;
                        }
                    """)
                    await cdp.detach()
                    
                    if address and len(address) > 20:
                        print(f"Got address from paste: {address[:10]}...{address[-6:]}")
                    else:
                        # Fallback to truncated
                        address = address_info.get('truncated')
                        if address:
                            print(f"Using truncated: {address}")
                except Exception as e:
                    print(f"Paste failed: {e}")
                    address = address_info.get('truncated')
                    
        except Exception as e:
            print(f"Error getting address: {e}")

        if not address:
            address = "ADDRESS_NOT_FOUND"
        
        print(f"Wallet Address: {address}")
        
        # 12. Export Private Key
        print("Exporting Private Key...")
        await asyncio.sleep(2)  # Pause for observation
        
        # Hamburger menu - use JavaScript to find and click
        print("Clicking hamburger menu...")
        
        clicked = await wallet_page.evaluate("""
            () => {
                const buttons = document.querySelectorAll('button');
                for (const btn of buttons) {
                    const path = btn.querySelector('path');
                    if (path) {
                        const d = path.getAttribute('d');
                        if (d && d.includes('M3 3H15') && d.includes('M3 9') && d.includes('M3 15H15')) {
                            btn.click();
                            return true;
                        }
                    }
                }
                return false;
            }
        """)
        
        if not clicked:
            print("ERROR: Hamburger menu not found!")
              
        # Wait for menu open
        await asyncio.sleep(1)
        
        # Click "Export Private Key" via JavaScript
        print("Clicking Export Private Key...")
        export_clicked = await wallet_page.evaluate("""
            () => {
                // Find by text content
                const elements = document.querySelectorAll('span, button, div');
                for (const el of elements) {
                    if (el.textContent && el.textContent.trim() === 'Export Private Key') {
                        el.click();
                        // Also try clicking parent if it's a button
                        if (el.parentElement) el.parentElement.click();
                        return true;
                    }
                }
                return false;
            }
        """)
        
        if not export_clicked:
            print("ERROR: Export Private Key not found!")
        
        await asyncio.sleep(1)
        
        # Confirm password
        print("Verifying password for export...")
        await wallet_page.wait_for_selector("input[type='password']", timeout=config.DEFAULT_TIMEOUT)
        await wallet_page.fill("input[type='password']", password)
        await asyncio.sleep(1)  # Pause before clicking
        await wallet_page.click("button:has-text('Continue')", timeout=5000)
        
        await asyncio.sleep(2)  # Pause for observation
        
        # Get Private Key
        await wallet_page.wait_for_selector("text=Private Key", timeout=config.DEFAULT_TIMEOUT) # "Your Endless Wallet Private Key"
        
        # Extract key
        await asyncio.sleep(2)  # Pause for observation
        private_key = "KEY_NOT_FOUND"
        
        # Extract private key from textarea element
        # Also try to get full address from this page if we only have truncated
        try:
            result = await wallet_page.evaluate("""
                () => {
                    let privateKey = null;
                    let fullAddress = null;
                    
                    // Private key is in a textarea element
                    const textarea = document.querySelector('textarea');
                    if (textarea && textarea.value) {
                        privateKey = textarea.value;
                    }
                    
                    // Address might be in page text (0x + 64 hex chars)
                    const text = document.body.innerText;
                    const addrMatch = text.match(/0x[a-fA-F0-9]{64}/);
                    if (addrMatch) {
                        fullAddress = addrMatch[0];
                    }
                    
                    return { privateKey, fullAddress };
                }
            """)
            
            if result.get('privateKey'):
                private_key = result['privateKey']
                print(f"Found private key: {private_key[:10]}...")
            else:
                print("Private key not found!")
            
            # Update address if we found full version
            if result.get('fullAddress') and (not address or '...' in str(address)):
                address = result['fullAddress']
                print(f"Updated address to full: {address[:10]}...{address[-6:]}")
                
        except Exception as e:
            print(f"Error extracting data: {e}")
        
        return address, mnemonic_str, private_key

    except Exception as e:
        print(f"Error during wallet registration: {e}")
        return None
