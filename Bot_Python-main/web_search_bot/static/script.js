let pollingInterval = null;
let columnArrayLength = 0;
let isStopping = false;

// ==========================
// START PROCESS
// ==========================
async function extractColumn() {
    const statusElement = document.getElementById("status");
    const outputElement = document.getElementById("output");
    const loadingIndicator = document.getElementById("loadingIndicator");
    const progressText = document.getElementById("progressText");
    const fileInput = document.getElementById("fileInput");
    const file = fileInput.files[0];

    if (!file) {
        statusElement.className = "error";
        statusElement.innerText = "No file selected.";
        return;
    }

    // Reset UI
    isStopping = false;
    clearInterval(pollingInterval);
    statusElement.className = "";
    statusElement.innerText = "Reading file...";
    outputElement.innerText = "";
    loadingIndicator.style.display = "none";

    const reader = new FileReader();

    reader.onload = async (e) => {
        try {
            const data = new Uint8Array(e.target.result);
            const workbook = XLSX.read(data, { type: "array" });

            const columnArray = [];

            for (let i = 0; i < workbook.SheetNames.length; i++) {
                const sheetName = workbook.SheetNames[i];
                const worksheet = workbook.Sheets[sheetName];

                statusElement.innerText =
                    `Reading worksheet ${i + 1} of ${workbook.SheetNames.length}: "${sheetName}"`;

                const rows = XLSX.utils.sheet_to_json(worksheet, { header: 1 });

                for (let r = 1; r < rows.length; r++) {
                    const row = rows[r];
                    if (row[0]) {
                        columnArray.push({
                            url: String(row[0]).trim(),
                            term: row[1] ? String(row[1]).trim() : "Giramille",
                            sheet: sheetName
                        });
                    }
                }
            }

            if (columnArray.length === 0) {
                statusElement.className = "error";
                statusElement.innerText = "No valid URLs found in Excel.";
                return;
            }

            columnArrayLength = columnArray.length;
            outputElement.innerText = JSON.stringify(columnArray, null, 2);

            document.getElementById("resultsTable").style.display = "none";
            progressText.innerText =
                `Preparing to process ${columnArrayLength} websites...`;

            loadingIndicator.style.display = "block";
            statusElement.innerText = "Starting processing...";

            const response = await fetch("/process-column", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ columnData: columnArray })
            });

            const responseData = await response.json();

            if (responseData.error) {
                loadingIndicator.style.display = "none";
                statusElement.className = "error";
                statusElement.innerText = responseData.error;
                return;
            }

            document.getElementById("resultsTable").style.display = "table";
            startPolling();

        } catch (err) {
            statusElement.className = "error";
            statusElement.innerText = "Error processing file.";
            console.error(err);
        }
    };

    reader.onerror = () => {
        statusElement.className = "error";
        statusElement.innerText = "File read error.";
    };

    reader.readAsArrayBuffer(file);
}

// ==========================
// STOP EXECUTION
// ==========================
async function stopExecution() {
    if (isStopping) return;

    isStopping = true;
    clearInterval(pollingInterval);

    const statusElement = document.getElementById("status");
    const loadingIndicator = document.getElementById("loadingIndicator");

    statusElement.className = "warning";
    statusElement.innerText = "Stopping processing...";
    loadingIndicator.style.display = "none";

    try {
        await fetch("/stop", { method: "POST" });
        statusElement.innerText = "Processing stopped.";
    } catch (err) {
        statusElement.className = "error";
        statusElement.innerText = "Failed to stop processing.";
        console.error(err);
    }
}

// ==========================
// POLLING
// ==========================
function startPolling() {
    clearInterval(pollingInterval);
    pollingInterval = setInterval(checkProgress, 1000);
}

async function checkProgress() {
    if (isStopping) return;

    try {
        const response = await fetch("/check-progress");
        const data = await response.json();

        if (!data || !Array.isArray(data.results)) return;

        updateResultsTable(data.results);

        const processedCount = data.results.filter(
            r => r.status_search_bar && r.status_search_bar !== "Processing..."
        ).length;

        const loopNumber =
            data.results.length > 0 ? data.results[0].number_of_loops : "-";

        document.getElementById("progressText").innerText =
            `${processedCount} of ${columnArrayLength} sites processed — Loop ${loopNumber}`;

        if (data.complete) {
            clearInterval(pollingInterval);
            document.getElementById("loadingIndicator").style.display = "none";

            const statusElement = document.getElementById("status");
            statusElement.className = data.error ? "error" : "success";
            statusElement.innerText = data.error
                ? `Error: ${data.error}`
                : "Processing completed.";
        }

    } catch (err) {
        console.error("Polling error:", err);
        clearInterval(pollingInterval);
    }
}

// ==========================
// TABLE UPDATE
// ==========================
function updateResultsTable(results) {
    const resultsBody = document.getElementById("resultsBody");
    resultsBody.innerHTML = "";

    results.forEach((result, i) => {
        const row = document.createElement("tr");

        row.appendChild(td(i + 1));
        row.appendChild(td(result.url));
        row.appendChild(td(result.worksheetNumber || "-"));
        row.appendChild(td(result.status_search_bar, statusClass(result.status_search_bar)));
        row.appendChild(td(result.status_content_search, statusClass(result.status_content_search)));
        row.appendChild(td(result.progress));

        resultsBody.appendChild(row);
    });
}

function td(text, className = "") {
    const cell = document.createElement("td");
    cell.textContent = text ?? "";
    if (className) cell.className = className;
    return cell;
}

// ==========================
// STATUS CLASS (LANGUAGE SAFE)
// ==========================
function statusClass(status) {
    if (!status) return "";

    const s = status.toLowerCase();

    if (s.includes("found")) return "success";
    if (s.includes("not found")) return "warning";
    if (s.includes("error")) return "error";
    if (s.includes("timeout")) return "warning";
    if (s.includes("processing")) return "processing";

    return "";
}

// ==========================
// REPORT
// ==========================
function generate_report() {
    const table = document.getElementById("resultsTable");
    if (!table || table.style.display === "none") {
        alert("No results available.");
        return;
    }

    const worksheet = XLSX.utils.table_to_sheet(table);
    const workbook = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(workbook, worksheet, "Results");

    const filename =
        `report_${new Date().toISOString().replace(/[:.]/g, "-")}.xlsx`;

    XLSX.writeFile(workbook, filename);
}
