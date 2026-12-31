"""Keep balanced project READMEs separate from complete printable manuals."""

from html.parser import HTMLParser
from pathlib import Path
from posixpath import relpath
import re
import unittest
from urllib.parse import urlsplit, unquote


ROOT = Path(__file__).resolve().parents[1]


class LocalImageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.sources.extend(value for key, value in attrs if key == "src")


class DocumentationLayoutTests(unittest.TestCase):
    def test_release_metadata_matches_installation_guides(self):
        try:
            import tomllib
        except ModuleNotFoundError:
            import tomli as tomllib
        import yaml

        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        citation = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
        self.assertEqual(citation["version"], project["version"])
        heading = f'## {project["version"]} - {citation["date-released"]}'
        notes = (ROOT / "docs/releases/CHANGELOG.md").read_text(encoding="utf-8")
        self.assertEqual(notes.splitlines()[0], heading)
        minimum = project["requires-python"].removeprefix(">=")
        for page in ("README.md", "docs/overview.zh-CN.md", "docs/user_guide.md",
                     "docs/user_guide.zh-CN.md", project["readme"]):
            with self.subTest(page=page):
                self.assertIn(f"Python {minimum}", (ROOT / page).read_text(encoding="utf-8"))

    def test_bilingual_navigation_and_release_files(self):
        english = (ROOT / "README.md").read_text(encoding="utf-8")
        chinese = (ROOT / "docs/overview.zh-CN.md").read_text(encoding="utf-8")
        self.assertIn('href="docs/overview.zh-CN.md"', english)
        self.assertIn('href="../README.md"', chinese)
        self.assertIn('href="docs/releases/CHANGELOG.md"', english)
        self.assertIn('href="releases/CHANGELOG.md"', chinese)
        manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8").splitlines()
        for page in ("docs/overview.zh-CN.md", "docs/releases/CHANGELOG.md", "docs/releases/pypi.md"):
            with self.subTest(page=page):
                self.assertTrue((ROOT / page).is_file())
                self.assertIn(f"include {page}", manifest)

    def test_homepages_keep_the_stepwise_sic_workflow_at_about_one_third_length(self):
        for name, guide in (("README.md", "user_guide.md"),
                            ("docs/overview.zh-CN.md", "user_guide.zh-CN.md")):
            with self.subTest(name=name):
                text = (ROOT / name).read_text(encoding="utf-8")
                manual = (ROOT / "docs" / guide).read_text(encoding="utf-8")
                ratio = len(text.splitlines()) / len(manual.splitlines())
                self.assertGreaterEqual(ratio, 0.25)
                self.assertLessEqual(ratio, 0.37)
                for snippet in (
                    "pip install zstar", "cd ZStar", "zstar config check",
                    "cd examples/3D_Bulk/SiC", "cp -r run work",
                    "zstar bec pre --stru STRU", "zstar bec run", "zstar bec post",
                    "zstar spectra pre --root spectra --response .",
                    "zstar spectra run --root spectra", "zstar spectra post --root spectra",
                    "zstar skill install", relpath(f"docs/{guide}", Path(name).parent.as_posix()),
                ):
                    self.assertIn(snippet, text)
                self.assertNotIn("--calculator abacus", text)
                self.assertNotIn("cd zstar\n", text)

    def test_homepages_preserve_core_scope_results_and_validation_figures(self):
        for name in ("README.md", "docs/overview.zh-CN.md"):
            with self.subTest(name=name):
                text = (ROOT / name).read_text(encoding="utf-8")
                for snippet in (
                    "Unified", "BEC/APT", "--dim", "q_GAPT", "7.440", "5.394",
                    "CP2K", "VASP", "Quantum ESPRESSO", "zstar piezo",
                    "LO-TO", "PYATB", "Slurm", "Torque", "Specified", "Current",
                    "Global", "--pp", "--orb", "4.18", "8.35", "zstar data db/qnep",
                    r"Z^*_{\kappa,\alpha\beta}",
                ):
                    self.assertIn(snippet, text)
                for image in (
                    "unified_workflow.png", "manuscript_spectroscopy.png",
                    "dielectric_response_examples.png", "unified_efficiency_benchmarks.png",
                    "potential_examples_2d.png",
                ):
                    path = f"docs/paper_figures/{image}"
                    self.assertIn(relpath(path, Path(name).parent.as_posix()), text)
                    self.assertTrue((ROOT / path).is_file())

    def test_sic_agent_prompts_install_the_current_skill_from_github_first(self):
        pages = (
            "README.md", "docs/overview.zh-CN.md", "docs/releases/pypi.md",
            "docs/README.md", "docs/README.zh-CN.md",
            "docs/user_guide.md", "docs/user_guide.zh-CN.md",
            "docs/agent_skill.md", "docs/agent_skill.zh-CN.md",
        )
        skill_path = "zstar/agent_skills/zstar-workflows"
        example_path = "examples/3D_Bulk/SiC"
        self.assertIn("name: zstar-workflows", (ROOT / skill_path / "SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue((ROOT / example_path / "run" / "STRU").is_file())
        for name in pages:
            with self.subTest(name=name):
                text = (ROOT / name).read_text(encoding="utf-8")
                self.assertNotIn("run-zstar-workflows", text)
                prompts = re.findall(r"^```text\n(.*?)^```$", text, re.M | re.S)
                prompt = next(p for p in prompts if skill_path in p and example_path in p)
                self.assertIn("https://github.com/xdzhu/ZStar", prompt)
                self.assertLess(prompt.index(skill_path), prompt.index(example_path))

    def test_full_guides_preserve_results_and_local_images(self):
        for name in ("user_guide.md", "user_guide.zh-CN.md"):
            with self.subTest(name=name):
                path = ROOT / "docs" / name
                text = path.read_text(encoding="utf-8")
                self.assertGreater(len(text.splitlines()), 750)
                for snippet in ("773", "7.440", "5.394", "q_GAPT", "CP2K", "VASP",
                                "PYATB", "Slurm", "Torque", "zstar-workflows"):
                    self.assertIn(snippet, text)
                parser = LocalImageParser()
                parser.feed(text)
                for source in parser.sources:
                    url = urlsplit(source)
                    if not url.scheme and not url.netloc:
                        self.assertTrue((path.parent / unquote(url.path)).is_file(), source)

    def test_displacement_plan_and_validation_links_are_published(self):
        for name in ("README.md", "docs/overview.zh-CN.md", "docs/user_guide.md",
                     "docs/user_guide.zh-CN.md"):
            with self.subTest(name=name):
                page = (ROOT / name).read_text(encoding="utf-8")
                self.assertIn("0.001 Å", page)
                self.assertIn("[PLAN]", page)
        record = "development/symmetry_abacus_validation.md"
        self.assertTrue((ROOT / "docs" / record).is_file())
        for name in ("workflow_diagnostics.md", "workflow_diagnostics.zh-CN.md"):
            page = (ROOT / "docs" / name).read_text(encoding="utf-8")
            self.assertIn(f"]({record})", page)
        self.assertIn(f"include docs/{record}", (ROOT / "MANIFEST.in").read_text(encoding="utf-8"))

    def test_pdf_renderer_reads_full_guides_relative_to_their_directory(self):
        renderer = (ROOT / "docs" / "render_readme_pdfs.mjs").read_text(encoding="utf-8")
        for guide, pdf in (("user_guide.md", "README.en.pdf"),
                           ("user_guide.zh-CN.md", "README.zh-CN.pdf")):
            self.assertIn(f'["docs/{guide}", "docs/{pdf}"', renderer)
        self.assertIn("path.resolve(sourceDirectory, cleanSrc)", renderer)

    def test_documentation_indexes_link_to_full_guides(self):
        for name, guide in (("README.md", "user_guide.md"),
                            ("README.zh-CN.md", "user_guide.zh-CN.md")):
            with self.subTest(name=name):
                text = (ROOT / "docs" / name).read_text(encoding="utf-8")
                self.assertIn(f"]({guide})", text)
                self.assertNotIn("cd zstar\n", text)
