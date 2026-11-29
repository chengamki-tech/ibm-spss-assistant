"""Regression tests for generated SPSS syntax (checked against IBM's command reference)."""
import pytest
from spss_mcp import syntax
from spss_mcp.spss_engine import SPSSError
from spss_mcp.tools import quick
from spss_mcp.tools.analysis import run_analysis
from spss_mcp.tools.export import export_output, export_chart, clear_output


def last(engine):
    return engine.execute.call_args.args[0]


def test_quick_and_run_analysis_generate_identical_syntax(engine):
    quick.logistic(engine, "y", "a,b", "ordinal", factors="a", covariates="c")
    direct = last(engine)
    run_analysis(engine, "logistic", {"dv": "y", "ivs": "a,b", "dv_type": "ordinal", "factors": "a", "covariates": "c"})
    assert last(engine) == direct
    assert direct.startswith("PLUM y BY a WITH c b\n") and "TPARALLEL" in direct


def test_ordinal_covariates_are_not_ignored(engine):
    run_analysis(engine, "logistic", {"dv": "y", "ivs": "a", "dv_type": "ordinal", "covariates": "c"})
    assert last(engine).startswith("PLUM y WITH c a\n")


def test_binary_logistic_marks_factors_categorical(engine):
    quick.logistic(engine, "y", "age", "binary", factors="sex,edu")
    s = last(engine)
    assert "/METHOD=ENTER age sex edu" in s and "/CATEGORICAL=sex edu" in s


def test_roc_syntax():
    s = syntax.build("roc", {"test_var": "x", "state_var": "d", "state_value": "1"})
    assert "/CRITERIA=CUTOFF(INCLUDE) TESTPOS(LARGE) DISTRIBUTION(FREE) CI(95)" in s
    assert "/PRINT=SE COORDINATES" in s and "/CI=" not in s


def test_cox_regression_syntax():
    s = syntax.build("survival", {"time": "t", "status": "s", "covariates": "age"})
    assert "/PRINT=CI(95) BASELINE\n" in s and "/PLOT SURVIVAL HAZARD." in s


def test_tree_syntax():
    s = syntax.build("tree", {"target": "y", "predictors": "a b", "method": "CRT"})
    assert "/TREE DISPLAY=TOPDOWN" in s and "/GROWTHLIMIT MAXDEPTH=3" in s
    assert "/METHOD TYPE=CRT\n" in s


def test_twostep_syntax():
    auto = syntax.build("cluster", {"variables": "a b", "method": "twostep"})
    assert "/NUMCLUSTERS AUTO 15 BIC" in auto and "/PRINT IC COUNT SUMMARY" in auto
    assert "TSC_" not in auto
    fixed = syntax.build("cluster", {"variables": "a b", "method": "twostep", "n_clusters": 4})
    assert "/NUMCLUSTERS FIXED=4" in fixed


def test_discriminant_group_range():
    assert "/GROUPS=g(1,3)" in syntax.build("discriminant", {"group": "g", "groups": "1 3", "variables": "a b"})


@pytest.mark.parametrize("test,variables", [("wilcoxon", "a,b,c"), ("friedman", "a,b")])
def test_related_samples_variable_counts(engine, test, variables):
    with pytest.raises(SPSSError):
        run_analysis(engine, "nonparametric", {"test": test, "variables": variables})
    engine.execute.assert_not_called()


def test_paired_ttest_both_paths(engine):
    quick.ttest_paired(engine, "pre", "post")
    direct = last(engine)
    run_analysis(engine, "ttest", {"paired": True, "dv": "pre,post"})
    assert last(engine) == direct and "PAIRS=pre WITH post (PAIRED)" in direct


def test_means_compare_includes_anova(engine):
    quick.means_compare(engine, "y", "g")
    assert "/STATISTICS ANOVA" in last(engine)


def test_explore_without_group_has_no_group_subcommands(engine):
    quick.explore(engine, "y")
    s = last(engine)
    assert " BY " not in s and "COMPARE" not in s and "NOTOTAL" not in s


def test_html_txt_export_use_session_log(engine, tmp_path):
    engine.export_log.return_value = "ok"
    path = tmp_path / "O'Brien.html"
    assert "html" in export_output(engine, "html", str(path))
    assert engine.export_log.call_args.args == (path.resolve().as_posix(), "html")
    engine.execute.assert_not_called()


@pytest.mark.parametrize("fmt,expected", [
    ("docx", "/DOC DOCUMENTFILE="), ("pdf", "/PDF DOCUMENTFILE="), ("xlsx", "/XLSX DOCUMENTFILE="),
])
def test_viewer_document_export_syntax(engine, tmp_path, fmt, expected):
    export_output(engine, fmt, str(tmp_path / f"out.{fmt}"))
    assert expected in last(engine)


def test_chart_export_uses_imageroot(engine, tmp_path):
    export_chart(engine, "png", str(tmp_path / "chart.png"))
    s = last(engine)
    assert f"/PNG IMAGEROOT='{(tmp_path / 'chart').resolve().as_posix()}'" in s
    assert "IMAGFILE" not in s and "WIDTH" not in s


def test_viewer_export_failure_suggests_html(engine, tmp_path):
    engine.execute.side_effect = SPSSError("Viewer not available")
    with pytest.raises(SPSSError, match="html"):
        export_output(engine, "pdf", str(tmp_path / "out.pdf"))


def test_clear_output_tolerates_headless(engine):
    engine.clear_log.return_value = 2
    engine.execute.side_effect = SPSSError("no viewer")
    assert "2" in clear_output(engine)
