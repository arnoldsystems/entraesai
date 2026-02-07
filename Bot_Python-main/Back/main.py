from flask import Flask, request, jsonify, send_from_directory
from playwright.sync_api import sync_playwright
from achar import search_and_scroll
import os
import time
import threading


# -----------------------------
# Flask app configuration
# -----------------------------
app = Flask(__name__)

# Ensure static folder exists
os.makedirs("static", exist_ok=True)

# Max time allowed per site (seconds)
SITE_PROCESSING_TIMEOUT = 30


# -----------------------------
# Global shared state
# -----------------------------
current_results = []
processing_complete = True
processing_error = None
stop_requested = False

# Lock to protect shared data across threads
lock = threading.Lock()


# -----------------------------
# Background processing logic
# -----------------------------
def process_sites(sites):
    global current_results, processing_complete, processing_error, stop_requested

    with lock:
        current_results = []
        processing_complete = False
        processing_error = None
        stop_requested = False

    total_sites = len(sites)

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=False,
                slow_mo=100,
                args=["--start-maximized"]
            )

            print(f"Browser started. Processing {total_sites} sites.")

            for index, site_data in enumerate(sites):
                # Stop requested → graceful shutdown
                if stop_requested:
                    print("Stop requested. Ending processing loop.")
                    break

                site_url = site_data.get("url", "")
                search_term = site_data.get("term", "Giramille")

                result = {
                    "url": site_url,
                    "status": "Processing...",
                    "progress": f"({index + 1} of {total_sites})"
                }

                with lock:
                    current_results.append(result)

                try:
                    page = browser.new_page()
                    page.set_default_timeout(SITE_PROCESSING_TIMEOUT * 1000)

                    print(f"Processing site {index + 1}: {site_url}")

                    # 1. Open DuckDuckGo
                    page.goto("https://duckduckgo.com", wait_until="load")

                    # 2. Search for site URL
                    page.fill("#searchbox_input", site_url)
                    page.press("#searchbox_input", "Enter")

                    # 3. Open first result
                    page.wait_for_selector("h2", state="visible")
                    page.click("h2")
                    page.wait_for_load_state("load")

                    # 4. Search inside site
                    found_bar, found_term = search_and_scroll(page, search_term)

                    if found_bar and found_term:
                        result["status"] = "Term found"
                    elif found_bar:
                        result["status"] = "Term not found"
                    else:
                        result["status"] = "Search bar not found"

                except Exception as e:
                    result["status"] = f"Error: {str(e)}"
                    print(f"Error on site {site_url}: {e}")

                finally:
                    with lock:
                        current_results[index] = result

                    if "page" in locals() and not page.is_closed():
                        page.close()

            browser.close()
            print("Browser closed.")

    except Exception as e:
        processing_error = str(e)
        print(f"Global error: {e}")

    with lock:
        processing_complete = True
        print("Processing finished.")


# -----------------------------
# API endpoints
# -----------------------------
@app.route("/process-column", methods=["POST"])
def process_column():
    global processing_complete

    if not processing_complete:
        return jsonify({"error": "Processing already running"}), 400

    data = request.json
    if not data or "columnData" not in data:
        return jsonify({"error": "Invalid request"}), 400

    thread = threading.Thread(
        target=process_sites,
        args=(data["columnData"],),
        daemon=True
    )
    thread.start()

    return jsonify({"message": "Processing started"}), 200


@app.route("/check-progress", methods=["GET"])
def check_progress():
    with lock:
        return jsonify({
            "results": current_results,
            "complete": processing_complete,
            "error": processing_error
        })


@app.route("/stop", methods=["POST"])
def stop_execution():
    global stop_requested
    stop_requested = True
    return jsonify({"message": "Stop signal received"}), 200


# -----------------------------
# Static file handling
# -----------------------------
@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/<path:path>")
def serve_static(path):
    return send_from_directory("static", path)


# -----------------------------
# App entry point
# -----------------------------
if __name__ == "__main__":
    print("Application running at http://localhost:5000")
    app.run(debug=True)
