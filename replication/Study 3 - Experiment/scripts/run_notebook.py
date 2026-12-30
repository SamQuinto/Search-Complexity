"""Execute the paper notebooks with the same Python used to launch this script."""
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import nbformat
from bs4 import BeautifulSoup
from jupyter_client import KernelManager
from nbclient import NotebookClient
from nbconvert import HTMLExporter


def execute(path):
    notebook = nbformat.read(path, as_version=4)
    # Bind the kernel to this environment even if another Python is registered.
    kernel = KernelManager(kernel_name="python3", ip="127.0.0.1")
    kernel.kernel_spec.argv = [
        sys.executable, "-I", "-B", "-m", "ipykernel_launcher", "-f", "{connection_file}",
    ]
    environment = os.environ.copy()
    environment.setdefault("OPENBLAS_NUM_THREADS", "1")
    try:
        NotebookClient(notebook, km=kernel, timeout=1800).execute(
            cwd=str(path.parent), env=environment,
        )
    finally:
        if kernel.has_kernel:
            kernel.shutdown_kernel(now=True)

    nbformat.validate(notebook)
    preview_file = path.with_name("03_experiment_preview.html")
    save_preview(notebook, path.name, preview_file)
    pending = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                dir=path.parent, delete=False) as destination:
            pending = Path(destination.name)
            nbformat.write(notebook, destination)
        pending.replace(path)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)



def save_preview(notebook, notebook_name, output):
    """Keep the study tables and prose readable in a browser with code folded."""
    exporter = HTMLExporter(exclude_input_prompt=True, exclude_output_prompt=True)
    html, _ = exporter.from_notebook_node(notebook)
    page = BeautifulSoup(html, "html.parser")
    for script in page.find_all("script"):
        script.decompose()
    page.title.string = "Study 3 replication preview"
    for link in page.find_all("a", href=output.name):
        link.decompose()
    for cell in page.select(".jp-CodeCell .jp-Cell-inputWrapper"):
        details = page.new_tag("details", attrs={"class": "jp-CodePreview"})
        summary = page.new_tag("summary")
        summary.string = "Show code"
        cell.wrap(details)
        details.insert(0, summary)

    nav = page.new_tag("nav", attrs={"style": "padding: 1.1rem 2rem; border-bottom: 1px solid #e8e1ed;"})
    open_notebook = page.new_tag("a", href=notebook_name)
    open_notebook.string = "Open the notebook"
    results = page.new_tag("a", href="#outcomes")
    results.string = "Jump to results"
    nav.append(open_notebook)
    nav.append(" · ")
    nav.append(results)
    page.body.insert(0, nav)
    style = page.new_tag("style")
    style.string = """
        body { max-width: 1030px; margin: auto; }
        .jp-CodePreview > summary { cursor: pointer; margin: .3rem 1rem .7rem; color: #4b345e; }
        .jp-OutputArea-output { overflow-x:auto; }
        .jp-RenderedHTMLCommon table { font-size: .94rem; }
        .jp-RenderedHTMLCommon table th, .jp-RenderedHTMLCommon table td { padding: .5em .75em; }
        .jp-RenderedHTMLCommon table th { background: #f4eff7; color: #32174f; }
        .jp-RenderedHTMLCommon details.exchange { margin: .55rem 0 1.05rem; }
        details.exchange summary { cursor:pointer; padding:.7rem 1rem; border:1px solid #e6deed;
            border-radius:5px; background:#faf8fc; color:#392152; }
        details.exchange summary:hover { background:#f0ebf6; }
        details.exchange table { width:100%; min-width:540px; table-layout:fixed; margin-top:.4rem; }
        .jp-RenderedHTMLCommon details.exchange tr > * { text-align:left !important;
            vertical-align:top; white-space:normal; overflow-wrap:break-word; }
        details.exchange tr > :first-child { width:8em; font-variant-numeric:tabular-nums; }
        details.exchange tr > :nth-child(2) { width:5em; }
        details.exchange tr.event td { background:#f2edf8; color:#3e195e; }
        details.exchange tr.speech td { background:#fff; border-bottom:1px solid #f1eef4; }
        .jp-RenderedHTMLCommon blockquote { border-color:#c3b0d7; background:#faf8fc;
            margin:.6em 0; padding:.7em 1em; }
        @media print { .jp-CodePreview,nav {display:none;} table,img {break-inside:avoid;} }
    """
    page.head.append(style)
    output.write_text(str(page), encoding="utf-8")


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Use Python 3.12 with the pinned requirements for this study.")
    path = Path(__file__).resolve().parents[1] / "03_experiment_replication.ipynb"
    print(f"Running {path.name} with {sys.executable}", flush=True)
    execute(path)
    print(f"Saved {path.name} and 03_experiment_preview.html", flush=True)
