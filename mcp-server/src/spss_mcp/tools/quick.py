"""Quick analysis tools — simplified, validated interfaces for common analyses.

Syntax lives in ``spss_mcp.syntax`` so these tools and ``spss_run_analysis``
always generate identical commands.
"""

from __future__ import annotations

from .. import syntax
from ..validation import validated


def _run(engine, kind, **params):
    return engine.execute(syntax.build(kind, params))


@validated
def descriptives(engine, variables: str = "ALL") -> str:
    """Descriptive statistics (mean, SD, min, max, skewness, kurtosis)."""
    return _run(engine, "descriptives", variables=variables)


@validated
def frequency(engine, variables: str) -> str:
    """Frequency tables with bar charts."""
    return _run(engine, "frequency", variables=variables, chart=True)


@validated
def ttest(engine, dv: str, group: str, groups: str = "1 2") -> str:
    """Independent samples t-test with effect sizes."""
    return _run(engine, "ttest", dv=dv, group=group, groups=groups)


@validated
def ttest_paired(engine, var1: str, var2: str) -> str:
    """Paired samples t-test with effect sizes."""
    return _run(engine, "ttest", dv=f"{var1} {var2}", paired=True)


@validated
def anova(engine, dv: str, factor: str, posthoc: str = "TUKEY BONFERRONI") -> str:
    """One-way ANOVA with Welch test and post-hoc comparisons."""
    return _run(engine, "anova", dv=dv, factor=factor, posthoc=posthoc)


@validated
def correlation(engine, variables: str, method: str = "PEARSON") -> str:
    """Pearson or Spearman bivariate correlations."""
    return _run(engine, "correlation", variables=variables, method=method)


@validated
def regression(engine, dv: str, ivs: str, method: str = "ENTER") -> str:
    """Linear regression: model summary, ANOVA and coefficients."""
    return _run(engine, "regression", dv=dv, ivs=ivs, method=method)


@validated
def crosstab(engine, row_var: str, col_var: str) -> str:
    """Cross-tabulation with chi-square, contingency coefficient and phi."""
    return _run(engine, "crosstab", row_var=row_var, col_var=col_var)


@validated
def reliability(engine, items: str, scale_name: str = "Scale") -> str:
    """Cronbach's alpha with item-total statistics."""
    return _run(engine, "reliability", items=items, scale_name=scale_name)


@validated
def factor(engine, variables: str, rotation: str = "VARIMAX") -> str:
    """Exploratory factor analysis (principal components, KMO/Bartlett)."""
    return _run(engine, "factor", variables=variables, rotation=rotation)


@validated
def logistic(engine, dv: str, ivs: str, dv_type: str = "binary",
             factors: str = "", covariates: str = "") -> str:
    """Binary (LOGISTIC REGRESSION) or ordinal (PLUM) logistic regression.

    ``factors`` are categorical predictors (``/CATEGORICAL`` for binary,
    ``BY`` for ordinal); ``covariates`` and remaining ``ivs`` are continuous.
    """
    return _run(engine, "logistic", dv=dv, ivs=ivs, dv_type=dv_type,
                factors=factors, covariates=covariates)


@validated
def explore(engine, variables: str, group: str | None = None) -> str:
    """Explore: descriptives, normality tests, boxplots and histograms."""
    return _run(engine, "explore", variables=variables, group=group)


@validated
def means_compare(engine, dv: str, group: str) -> str:
    """Group means, SD and counts with an ANOVA table."""
    return _run(engine, "means_compare", dv=dv, group=group)


@validated
def normality_test(engine, variables: str) -> str:
    """Shapiro-Wilk and Kolmogorov-Smirnov normality tests (via EXAMINE)."""
    return _run(engine, "normality_test", variables=variables)


@validated
def levenes_test(engine, dv: str, group: str) -> str:
    """Levene's test for equality of variances (via ONEWAY)."""
    return _run(engine, "levenes_test", dv=dv, group=group)
