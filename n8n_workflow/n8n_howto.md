# n8n Workflows

This directory contains n8n workflow templates for the AD Rules Extraction & Validation system.

## Current workflow
### ad_extraction_workflow.json (Template)

**Description:** This workflow automates the process of extracting Airworthiness Directive (AD) information from PDF documents using an LLM, validating the extracted data, and merging it into a database.

**Workflow Steps:**
1. **Trigger**: for now, manual trigger by clicking "Execute Workflow" (possible to extend with slack/discord trigger)
2. **Read PDF**: Upload PDF file
3. **Extract Text**: Call `/convert_to_pdf` endpoint (parse text via PyPdf2)
4. **LLM Processing**: Send text to LLM with prompt from `n8n_workflow/llm_prompt.md`
5. **Validate**: Call `/validate` endpoint with LLM output (to validate and sanitize the JSON)
6. **Merge**: Call `/merge` endpoint to save to database
7. (NOT YET) **Notification**: Possible to extend with slack/discord notification on success/failure

**Required Configuration:**
- API URL: Your FastAPI server URL (e.g., `http://localhost:8000`)
- LLM API: Credentials for your chosen LLM provider (Here I used Gemini API since it has pretty good free tier quota)

---

## Importing Workflows into n8n from UI

1. Open n8n
2. Click **"Add Workflow"** or go to Workflows page
3. Click **"Import from File"** (or press Ctrl+O)
4. Select the JSON file from this directory
5. Configure the nodes with your credentials:
   - API endpoints (point to the running FastAPI for the requests nodes)
   - LLM credentials

## Workflow Diagram

```
[Manual Trigger] → [PDF Source] → [Extract Text] → [LLM] → [Validate] → [Merge]
```


## Node Configuration Details

### 1. **Trigger Node** (Manual Trigger or Schedule)

**Node Type:** `Manual Trigger`
Since it's still testing , use Manual Trigger. For production, we can use on mentioned trigger in slack or something

---

### 2. **Read Binary File Node** (Read PDF)

**Node Type:** `Read Binary File`

**Configuration:**
- **File Path:** `/path/to/your/EASA_AD_2025-0254_1.pdf` (or any AD PDF file)
- **Property Name:** `data`

This reads the PDF file as binary data for upload.

---

### 3. **HTTP Request Node** (Convert PDF to Text)

**Node Type:** `HTTP Request`

**Configuration:**
- **Method:** `POST`
- **URL:** `http://localhost:8000/convert_to_pdf`
- **Authentication:** None
- **Send Body:** ON
- **Body Content Type:** Form-Data
- **Body parameters:**
  - **Binary Property:** `n8n binary file`
  - **Name:** `file`
  - **Type:** `data`
**Expected Response:**
```json
{
  "success": true,
  "filename": "EASA_AD_2025-0254_1.pdf",
  "page_count": 5,
  "text": "Full extracted text here..."
}
```

**Output Expression to Use:**
- PDF Text: `{{ $json.text }}`

---

### 4. **LLM Node** (Extract AD Information)

**Node Type:** `Google Gemini (PaLM)` or your preferred LLM node

**Configuration:**
- **Resource:** Text
- **Operation:** Message a model
- **Model:** `gemini-2.5-flash` (or any other model you prefer)
- **Prompt:** please refer to `n8n_workflow/llm_prompt.md`

**Prompt Config:**
- first prompt should be the system/model prompt for instructions
- second prompt should be the user prompt with the extracted text from previous step

**Important Settings:**
- **Temperature:** `0.1` (for consistent extraction)

**Expected Response:** Raw JSON text containing the AD data

---

### 5. **Code Node** (Parse LLM Response)

**Node Type:** `Code`

**Language:** Python (or JavaScript if you prefer that)
**Purpose:** Parse the LLM response because it has the markdown code block around the JSON.

**Python Code:**
```python
import json
import re

# Get the LLM response
llm_response = _input.first().json.content.parts[0].text

# Remove markdown code blocks if present
json_text = llm_response
if '```json' in json_text:
    json_text = json_text.split('```json')[1].split('```')[0]
elif '```' in json_text:
    json_text = json_text.split('```')[1].split('```')[0]

# Parse JSON
parsed_data = json.loads(json_text.strip())

return {'json': parsed_data}
```

---

### 6. **HTTP Request Node** (Validate with API)

**Node Type:** `HTTP Request`

**Configuration:**
- **Method:** `POST`
- **URL:** `http://localhost:8000/validate`
- **Authentication:** None
- **Send Headers:** ON
- **Header Name:** `Content-Type`
- **Header Value:** `application/json`
- **Send Body:** ON
- **Body Content Type:** JSON
- **Specify Body:** Using JSON
- **JSON Body:** `{{ $json }}`

**Expected Response:**
```json
{
  "valid": true,
  "message": "Validation successful",
  "data": { ...validated AD data... }
}
```

**Error Handling:**
Add an **IF** node after this to check if validation succeeded:
- **Condition:** `{{ $json.valid === true }}`
- **True branch:** Continue to merge
- **False branch:** Send error notification

---

### 7. **HTTP Request Node** (Merge to Database)

**Node Type:** `HTTP Request`

**Configuration:**
- **Method:** `POST`
- **URL:** `http://localhost:8000/merge?overwrite=false`
  - Use `overwrite=true` if you want to replace existing entries
- **Authentication:** None
- **Send Headers:** ON
- **Header Name:** `Content-Type`
- **Header Value:** `application/json`
- **Send Body:** ON
- **Body Content Type:** JSON
- **Specify Body:** Using JSON
- **JSON Body:** `{{ $json.data }}`

**Expected Response:**
```json
{
  "success": true,
  "message": "AD 2024-15-22 merged successfully",
  "total_ads": 1, // depending on how many ADs existed in the json
  "overwritten": false
}
```

## How the workflow will look
More or less, the workflow will look like this:
![alt text](workflow.png)