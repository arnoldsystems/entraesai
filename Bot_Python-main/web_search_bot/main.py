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

# Ensure static directory exists
os.makedirs("static", exist_ok=True)

# Max allowed time per site (seconds)
SITE_PROCESSING_TIMEOUT = 30


# -----------------------------
# Global shared state
# -----------------------------
current_results = []
processing_complete = True
processing_error = None
stop_requested = False
number_of_loops = 0

# Lock to protect shared state
lock = threading.Lock()


# -----------------------------
# Background processing logic
# -----------------------------
def process_sites(sites):
    global current_results, processing_complete, processing_error
    global stop_requested, number_of_loops

    number_of_loops = 0

    # 🔄 Controlled infinite loop (client requirement)
    while not stop_requested:
        number_of_loops += 1

        with lock:
            current_results = []
            processing_complete = False
            processing_error = None

        total_sites = len(sites)

        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    headless=False,
                    slow_mo=300,
                    args=[
                        "--start-maximized",
                        "--disable-notifications",
                        "--disable-infobars"
                    ]
                )

                print(f"Loop {number_of_loops}: processing {total_sites} sites")

                for index, site_data in enumerate(sites):

                    # ✅ STOP CHECK (CRITICAL)
                    if stop_requested:
                        print("Stop requested. Exiting site loop.")
                        break

                    site_url = site_data.get("url", "")
                    search_term = site_data.get("term", "Giramille")

                    result = {
                        "url": site_url,
                        "worksheetNumber": number_of_loops,
                        "status": "Processing...",
                        "status_search_bar": "Processing...",
                        "status_content_search": "Processing...",
                        "progress": f"({index + 1} of {total_sites})",
                        "number_of_loops": number_of_loops
                    }

                    with lock:
                        current_results.append(result)

                    try:
                        page = browser.new_page()
                        page.set_default_timeout(SITE_PROCESSING_TIMEOUT * 1000)
                        start_time = time.time()

                        # 1. Open DuckDuckGo
                        page.goto("https://duckduckgo.com", wait_until="load")

                        # 2. Search for site URL
                        page.fill("#searchbox_input", site_url)
                        page.press("#searchbox_input", "Enter")

                        # 3. Open first result
                        page.wait_for_selector("h2", state="visible")
                        page.click("h2")
                        page.wait_for_load_state("load")

                        # Timeout guard
                        if time.time() - start_time > SITE_PROCESSING_TIMEOUT:
                            raise TimeoutError("Site processing timeout")

                        # 4. Search inside the website
                        search_field_found, search_success = search_and_scroll(
                            page, search_term
                        )

                        if not search_field_found:
                            result["status_search_bar"] = "Search field not found"
                            result["status_content_search"] = "Unable to perform search"
                        else:
                            result["status_search_bar"] = "Search field found"
                            result["status_content_search"] = (
                                "Term found" if search_success else "Term not found"
                            )

                    except TimeoutError as e:
                        result["status"] = f"Timeout: {str(e)}"
                        result["status_search_bar"] = "Timeout"
                        result["status_content_search"] = "-"

                    except Exception as e:
                        result["status"] = f"Error: {str(e)}"
                        result["status_search_bar"] = "Error"
                        result["status_content_search"] = "-"

                    finally:
                        with lock:
                            current_results[index] = result

                        if "page" in locals() and not page.is_closed():
                            page.close()

                browser.close()
                print(f"Loop {number_of_loops}: browser closed")

        except Exception as e:
            processing_error = str(e)
            print(f"Global error: {processing_error}")

        with lock:
            processing_complete = True

        print("Loop completed. Restarting...\n")

    print("Processing stopped completely.")


# -----------------------------
# API endpoints
# -----------------------------
@app.route("/process-column", methods=["POST"])
def process_column():
    global processing_complete, stop_requested

    if not processing_complete:
        return jsonify({"error": "Processing already running"}), 400

    data = request.json
    if not data or "columnData" not in data:
        return jsonify({"error": "Invalid request format"}), 400

    stop_requested = False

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
    print("Application started at http://localhost:5000")
    app.run(debug=True)
