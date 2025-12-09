# Report

This report summarizes the rationale behind architectural and implementation decisions I made for this project.

## Why LLM-Based AD Rules Extraction?

After a quick skim through 2 sample AD documents (see `data/*.pdf`), I found that the text formats are quite complex and varied (somewhat semi-structured but with many quirks and inconsistencies). Therefore, I chose to use Large Language Models (LLMs) for the extraction of AD rules. Traditional rule-based parsing would likely struggle with the inconsistencies and implementing parsing logic and regex for all the edge cases would be time-consuming and brittle when faced with new AD formats (and I'm not really expert in writing regex parsers stuff anyway).

More or less, below are the key reasons why I chose LLMs for this task, in bullet points:
- **Format Inconsistencies**: While AD documents follow some general structure, there are still variations in how information is presented.
- **Complex Language**: ADs often use technical language and legalese that can be difficult to parse with simple rules (or languages that are still alien for me :D).
- **Scalability**: As new AD documents are released, the LLM can adapt to new formats without needing to rewrite parsing logic.


### **Trade off that I could think of**
There are of course trade offs in using LLMs for this task, which I will list below:
- **Cost**: LLM API calls can incur costs, especially when the documents are lengthy and require more tokens. (Here I used Gemini API which has a pretty good free tier quota.)
- **Latency**: LLM processing can introduce latency compared to local parsing, I suppose.
- **Offline Capability**: This should be obvious but the reason I put it here is because we depend on the LLM API availability, so if the API is down or unreachable, the extraction process would be affected. (I tried local LLMs like Llama2 but the performance is not quite great since the model size is limited by my hardware resources and the context window is small.)
- **Hallucination Risks**: While LLMs are powerful, they "hallucinate" to the extent that constantly surprises me, they'd literally make up information that is not present (nor sometimes asked). To prevent this, like any asian parent would, I provided very strict and detailed instructions in the prompt (see `n8n_workflow/llm_prompt.md`) to minimize hallucination risks and ensure the output adheres to the expected JSON schema.

### **How I prevent the hallucination risks**
While I cannot completely solve all the trade offs above, like cost and latency, preventing hallucination risks is something that I can do, well, to a reasonable extent. Here are the strategies I put:
- **Detailed Prompting**: I provided very detailed and explicit instructions in the prompt (see `n8n_workflow/llm_prompt.md`) to guide the LLM on exactly what to extract and how to format it.
- **Sanitization & Validation via Pydantic**: After receiving the LLM output, I validate and sanitize the data using strict Pydantic schemas (see `ad_validator/schemas.py`). For now, I set the `extra` parameter to default (forbid) to reject any unexpected *creativity* from the LLM. This ensures that even if the LLM output deviates slightly, only valid data is accepted.

### Note on LLM
Though the current prompt and pydantic schema works quite well, it is still a zero-shot approach and there is no validation / verification step to check if the extracted informations (especially numerical values like AD numbers, supersedes ADs, etc) are correct against the source document. This could be improved with few-shot prompting (providing examples of correct extraction) or implementing a verification step where the extracted data is cross-checked against the source text to ensure accuracy (though this would require more time and effort to implement). But for now, I think this is already quite okay.

## Why n8n for workflow automation vs custom scripts/API?
The reason I chose n8n for the rules extraction workflow is rather straightforward and a bit selfish: I recently started learning n8n and I wanted to solidify my understanding by applying it to a real-world use case. Additionally, n8n provides a visual interface for designing workflows, which can make it easier to understand and manage the various members (including the non-techs) involved. Moreover, n8n's trigger-based flow allows for easy automation through channels like Slack or Discord, which is convenient to set up in like, a team or company environment.
For more details on the n8n workflow, please refer to `n8n_workflow/n8n_howto.md`. But for TL:DR, the current workflow still uses manual trigger, load PDF from local file system, store/merge the extracted AD data into local JSON database, and do not have any noitification steps yet, but it can be easily extended to include those features in the future, I think.

## Why Text over Document/PDF input to LLM?
While using Document/PDF input directly to LLMs would be more straightforward and retain more formatting information, I chose to extract text from the PDF (using PyPDF2) mainly because of these 2 reasons:
- **Cost**: Document/PDF processing in LLMs uses vision models which are generally more expensive than text-based models. Though I am aware that using text extraction might lose some formatting information, the parsed text results from PyPDF2 are generally quite good so far.
- **Simplicity**: Extracting text first allows me to preprocess or clean the text (if needed) before sending it to the LLM, which can help improve extraction accuracy.

## Why FastAPI for the backend API?
The reason for this is more or less the same as n8n. FastAPI and Django are the two frameworks that I recently started learning, using Django seems like an overkill for the scale of this project.

## Why Pydantic for validation?
I think this is pretty obvious as well, Pydantic provides a robust and easy-to-use way to define data schemas and validate data against those schemas. Given the complexity of the AD structure, and LLM output with potential inconsistencies, Pydantic is a great fit to ensure data integrity. It allows me to define clear models for the AD data, and automatically handles type checking, required fields, and nested structures. This reduces the chances of errors and makes the codebase cleaner and more maintainable. Though I might not use the full-potential of Pydantic features yet (for this project) but I believe the current usage is already quite okay?.

## Things that I could done better (if I had more time and knowledge):
- **A more robust storage solution**: Currently, I used a simple JSON file as the database to store the merged AD data. While this is sufficient for demonstration purposes, a more robust solution like JSONB in PostgreSQL would be better for scalability and querying, I suppose. (as mentioned by Claude when I asked them about this, though I have not yet explored JSONB in Postgres myself so I need to learn more about it first)
- **More comprehensive testing**: While I have included some basic tests (most are helped by Claude Code), I could have added more comprehensive tests, especially for edge cases in the AD extraction and validation process.
- **Enhanced LLM prompt engineering**: As mentioned in [Note-on-LLM](#note-on-llm), I could have experimented with few-shot prompting or more advanced prompt engineering techniques to further improve the accuracy and reliability of the LLM extraction.
- **Improved n8n workflow**: The current n8n workflow, as mentioned, is quite basic and still a manual trigger without any notification steps.

## Result
As a result of the above decisions, I have successfully implemented a system that can extract, validate, and store Airworthiness Directive (AD) data from PDF documents using LLMs, FastAPI, Pydantic, and n8n. Below is a table summarizing the test results:

| Aircraft Model | MSN | Modifications | EASA-AD-2025-0254 | FAA-AD-2025-23-53 |
|----------------|-----|---------------|-------------------|-------------------|
| MD-11 | 48123 | None | Not applicable |Affected |
| DC-10-30F | 47890 | None | Not applicable | Affected |
| Boeing 737-800 | 30123 | None | Not applicable | Not applicable |
| A320-214 | 5234 | None | Affected | Not applicable |
| A320-232 | 6789 | mod 24591 (production) | Not affected | Not applicable |
| A320-214 | 7456 | SB A320-57-1089 Rev 04 | Not affected | Not applicable |
| A321-111 | 8123 | None | Affected | Not applicable |
| A321-112 | 364 | mod 24977 (production) | Not affected | Not applicable |
| A319-100 | 9234 | None | Not applicable | Not applicable |
| MD-10-10F | 46234 | None | Not applicable | Affected |
| MD-11F | 48400 | None | Not applicable | Affected |
| A320-214 | 4500 | mod 24591 (production) | Not affected | Not applicable |
| A320-214 | 4500 | None | Affected | Not applicable |

- you can find the detailed test data and results in `data/test.csv` and `data/results.csv`. the bottom 3 rows are additional test cases that I added from example results.
- you can run the evaluation yourself by following the instructions in the README under "CLI Tools" -> "Batch Evaluation from CSV".

## Conclusion
- LLM-based extraction is effective for handling complex and varied AD document formats, despite running on zero-shot approach.
- Pydantic ensures data integrity through strict validation.

## Tools used:
- n8n for workflow automation
- FastAPI for backend API
- Pydantic for data validation
- Gemini LLM for text extraction from AD documents
- PyPDF2 for PDF text extraction
- Claude Code for code assistance and review.

## Time spent
Approx 3 hours over 2 days:
- ~15 mins: initial project setup and skim through AD documents
- ~30 mins: design LLM prompt and Pydantic schemas (then ask Claude Code for review and implementation)
- ~30 mins: n8n workflow design and implementation
- ~1 hour: testing, debugging, and refining the prompt and validation logic here and there
- ~45 mins: writing this report and final review.