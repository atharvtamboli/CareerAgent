import re

# Match complete terms, including punctuation in language and framework names.
TERMS = (
    """
Python|JavaScript|TypeScript|Java|C++|C#|.NET|Rust|Golang|Kotlin|Swift|PHP|Ruby|Scala|Dart|HTML|CSS|
React|Next.js|Vue|Angular|Node.js|Express.js|Tailwind CSS|Django|Flask|FastAPI|Spring Boot|Flutter|
Android|iOS|SQL|PostgreSQL|MySQL|MongoDB|Redis|GraphQL|REST API|Git|GitHub Actions|Linux|Docker|
Kubernetes|AWS|Azure|Google Cloud|Terraform|Kafka|Spark|Pandas|NumPy|PyTorch|TensorFlow|Machine Learning|
Deep Learning|Natural Language Processing|Computer Vision|Data Analysis|Data Science|Data Engineering|
Tableau|Power BI|Excel|Google Sheets|Looker|Statistics|Figma|User Research|Product Design|UX|UI|
Project Management|Product Management|Agile|Scrum|Jira|Selenium|Pytest|Salesforce|HubSpot|CRM|SEO|
Digital Marketing|Content Marketing|Copywriting|Social Media|Financial Modeling|Accounting|Business Development
""".strip()
    .replace("\n", "")
    .split("|")
)
ALIASES = {term.casefold(): term for term in TERMS}
ALIASES.update(
    {
        "react.js": "React",
        "reactjs": "React",
        "nextjs": "Next.js",
        "nodejs": "Node.js",
        "postgres": "PostgreSQL",
        "gcp": "Google Cloud",
        "amazon web services": "AWS",
        "rest apis": "REST API",
        "restful apis": "REST API",
        "restful api": "REST API",
        "ml": "Machine Learning",
        "nlp": "Natural Language Processing",
        "k8s": "Kubernetes",
        "powerbi": "Power BI",
        "vue.js": "Vue",
        "tailwind": "Tailwind CSS",
    }
)
PATTERN = re.compile(
    r"(?<![\w+#])(?:"
    + "|".join(map(re.escape, sorted(ALIASES, key=len, reverse=True)))
    + r")(?![\w+#])"
)


def mentions(text: str) -> list[str]:
    normalized = " ".join(text.casefold().split())
    return sorted({ALIASES[m.group()] for m in PATTERN.finditer(normalized)})
