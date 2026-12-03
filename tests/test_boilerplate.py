from course_rag.boilerplate import clean_by_file, find_boilerplate, normalize, strip_boilerplate

FOOTER = "this lecture used slides from G. Michelogiannakis"


def slide(number: int, body: str) -> str:
    # pypdf glues the page number onto the lecture line on some pages (found in F0)
    return f"{number}DAT575 - Lecture 3\n{FOOTER}\n{body}\n{number}"


def test_normalize_ignores_digits_case_and_spaces():
    assert normalize("24DAT575 - Lecture 1 ") == normalize("dat575  - Lecture 3")


def test_footer_with_changing_page_numbers_is_found():
    pages = [slide(n, f"topic {chr(97 + n)}") for n in range(1, 5)]
    found = find_boilerplate(pages)
    assert normalize(FOOTER) in found and normalize("DAT575 - Lecture 3") in found


def test_content_lines_are_kept_and_page_numbers_dropped():
    pages = [slide(1, "Valiant routing"), slide(2, "Dateline"), slide(3, "Torus"), slide(4, "Mesh")]
    cleaned = strip_boilerplate(pages[0], find_boilerplate(pages))
    assert cleaned == "Valiant routing"


def test_a_line_on_under_half_of_the_pages_is_not_boilerplate():
    pages = ["Routing\nA", "Routing\nB", "C", "D", "E"]  # "Routing" on 2 of 5 pages
    assert find_boilerplate(pages) == set()


def test_too_few_pages_means_no_boilerplate():
    assert find_boilerplate(["same\nx", "same\ny"]) == set()  # 2 pages: below MIN_PAGES


def test_detection_is_per_file_and_order_is_kept():
    files = ["L3.pdf"] * 3 + ["lab.cfg"]
    texts = ["L3 footer\na", "L3 footer\nb", "L3 footer\nc", "L3 footer\nk = 8;"]
    cleaned = clean_by_file(files, texts, min_remaining=0)  # tests detection only, not the length rule
    assert cleaned == ["a", "b", "c", "L3 footer\nk = 8;"]  # the cfg file keeps it


def test_a_page_with_only_boilerplate_keeps_its_original_text():
    texts = ["L3 footer\na", "L3 footer\nb", "L3 footer\n7"]  # page 3: footer + page number only
    assert clean_by_file(["L3.pdf"] * 3, texts)[2] == "L3 footer\n7"  # decision A: nothing to embed otherwise


def test_q12a_only_pages_with_enough_text_left_are_cleaned():
    long_body = "x" * 120
    texts = ["L3 footer\n" + long_body, "L3 footer\nRouter Pipeline", "L3 footer\nshort"]
    cleaned = clean_by_file(["L3.pdf"] * 3, texts, min_remaining=100)
    assert cleaned[0] == long_body  # enough content: footer removed
    assert cleaned[1] == "L3 footer\nRouter Pipeline"  # title-only slide keeps the footer (length normalizer)
