import sys
import markdown

def convert_markdown_to_html(md_text):
    """Converts a Markdown string to an HTML string."""
    html = markdown.markdown(md_text, extensions=['fenced_code', 'tables', 'sane_lists'])
    return html

if __name__ == "__main__":
    markdown_content = sys.stdin.read()
    html_output = convert_markdown_to_html(markdown_content)
    # Wrap in a basic HTML document structure
    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Markdown Content</title>
<style>
  body {{ font-family: sans-serif; max-width: 800px; margin: 40px auto; padding: 0 20px; }}
  pre {{ background-color: #f4f4f4; padding: 1em; border-radius: 5px; }}
  code {{ font-family: monospace; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ border: 1px solid #ddd; padding: 8px; }}
  th {{ background-color: #f2f2f2; }}
</style>
</head>
<body>
{html_output}
</body>
</html>"""
    sys.stdout.write(full_html)
