"""Regression checks for article sources, TeX rendering, and deep links."""

import re
import unittest

from tools.build_articles import load_articles, render_body


class ArticleTests(unittest.TestCase):
    def test_published_links_and_figures(self):
        pages = {a["slug"]: a["body"] for a in load_articles()}
        for slug in ("actuarial", "statistics", "second_note", "monte_carlo", "slay_the_spire"):
            self.assertIn(slug, pages)
        for slug, count in (("statistics", 6), ("slay_the_spire", 2)):
            for n in range(1, count + 1):
                self.assertIn(f'id="section-{n}"', pages[slug])
        self.assertIn("0. 通用符号", pages["actuarial"])
        self.assertIn(r"{}_{m|n}A_x", pages["actuarial"])
        self.assertGreaterEqual(pages["monte_carlo"].count("<figure "), 6)
        self.assertIn("&lt;html&gt;", pages["second_note"])
        for slug, body in pages.items():
            ids = re.findall(r'\bid="([^"]+)"', body)
            self.assertEqual(len(ids), len(set(ids)), slug)
            for target in re.findall(r'href="#([^"]+)"', body):
                self.assertIn(target, ids, slug)

    def test_tex_is_not_consumed_by_markdown(self):
        body = render_body(r"""正文 $a_i < b_j$ 和 $x^\ast$。
$$
\begin{aligned} f(x)&=x^2 \\ g(x)&=1 \end{aligned}
$$

| notation | value |
| --- | --- |
| $a\|b$ | 3 |

~~~
$not_math$
~~~
""")
        self.assertIn(r"\(a_i &lt; b_j\)", body)
        self.assertIn(r"\(x^\ast\)", body)
        self.assertIn(r"f(x)&amp;=x^2 \\ g(x)&amp;=1", body)
        self.assertIn(r"<td>\(a|b\)</td>", body)
        self.assertIn("$not_math$", body)
        self.assertIn("$abc$", render_body("$abc$", math=False))
        with self.assertRaisesRegex(ValueError, "未闭合"):
            render_body("$$\nx^2\n")

    def test_headings_and_code(self):
        body = render_body("## [说明] 总览 {#intro}\n\n~~~\n## ignored\n~~~\n\n"
                           "## 4. 章节\n### 4.2 例子\n## 结论 {#results}")
        self.assertIn('href="#section-4-2"', body)
        self.assertIn('href="#results"', body)
        self.assertNotIn('href="#intro"', body)
        self.assertNotIn('href="#section-ignored"', body)
        with self.assertRaisesRegex(ValueError, "重复章节"):
            render_body("## One {#same}\n## Two {#same}")
