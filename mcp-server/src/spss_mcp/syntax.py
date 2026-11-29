"""Single source of SPSS syntax for structured tools.

Every builder receives parameters that already passed ``validation.parameters``:
variable lists are space-separated identifiers, options are upper-case keywords
and labels are quote-escaped. Builders never execute anything.
"""
from __future__ import annotations

from .spss_engine import SPSSError


def _words(value):
    return (value or "").split()


def _join(*lists):
    """Space-join variable lists, dropping duplicates while keeping order."""
    seen = []
    for name in (w for value in lists for w in _words(value)):
        if name not in seen:
            seen.append(name)
    return " ".join(seen)


def descriptives(p):
    return (f"DESCRIPTIVES VARIABLES={p.get('variables', 'ALL')}\n"
            f"  /STATISTICS=MEAN STDDEV MIN MAX SKEWNESS KURTOSIS.")


def frequency(p):
    syntax = f"FREQUENCIES VARIABLES={p.get('variables', 'ALL')}"
    if p.get("chart"):
        syntax += "\n  /BARCHART FREQ"
    return syntax + "\n  /ORDER=ANALYSIS."


def ttest(p):
    if p.get("paired"):
        var1, var2 = _words(p["dv"])
        return (f"T-TEST PAIRS={var1} WITH {var2} (PAIRED)\n"
                f"  /ES DISPLAY(TRUE)\n"
                f"  /CRITERIA=CI(.95).")
    return (f"T-TEST GROUPS={p['group']}({p.get('groups', '1 2')})\n"
            f"  /VARIABLES={p['dv']}\n"
            f"  /ES DISPLAY(TRUE)\n"
            f"  /CRITERIA=CI(.95).")


def anova(p):
    return (f"ONEWAY {p['dv']} BY {p['factor']}\n"
            f"  /STATISTICS DESCRIPTIVES HOMOGENEITY WELCH\n"
            f"  /PLOT MEANS\n"
            f"  /POSTHOC={p.get('posthoc', 'TUKEY BONFERRONI')} ALPHA(0.05).")


def correlation(p):
    if p.get("method", "PEARSON") == "SPEARMAN":
        return (f"NONPAR CORR\n"
                f"  /VARIABLES={p['variables']}\n"
                f"  /PRINT=SPEARMAN TWOTAIL NOSIG FULL\n"
                f"  /MISSING=PAIRWISE.")
    return (f"CORRELATIONS\n"
            f"  /VARIABLES={p['variables']}\n"
            f"  /PRINT=TWOTAIL NOSIG FULL\n"
            f"  /MISSING=PAIRWISE.")


def regression(p):
    # Diagnostics subcommands are intentionally omitted (see README).
    return (f"REGRESSION\n"
            f"  /MISSING LISTWISE\n"
            f"  /DEPENDENT {p['dv']}\n"
            f"  /METHOD={p.get('method', 'ENTER')} {p['ivs']}.")


def crosstab(p):
    return (f"CROSSTABS\n"
            f"  /TABLES={p['row_var']} BY {p['col_var']}\n"
            f"  /FORMAT=AVALUE TABLES\n"
            f"  /STATISTICS={p.get('statistics', 'CHISQ CC PHI')}\n"
            f"  /CELLS=COUNT ROW COLUMN TOTAL EXPECTED\n"
            f"  /COUNT ROUND CELL\n"
            f"  /BARCHART.")


def reliability(p):
    return (f"RELIABILITY\n"
            f"  /VARIABLES={p['items']}\n"
            f"  /SCALE('{p.get('scale_name', 'Scale')}') ALL\n"
            f"  /MODEL=ALPHA\n"
            f"  /STATISTICS=DESCRIPTIVE SCALE CORR\n"
            f"  /SUMMARY=TOTAL.")


def factor(p):
    return (f"FACTOR\n"
            f"  /VARIABLES {p['variables']}\n"
            f"  /MISSING LISTWISE\n"
            f"  /PRINT INITIAL KMO AIC EXTRACTION ROTATION\n"
            f"  /FORMAT SORT BLANK(.40)\n"
            f"  /PLOT EIGEN\n"
            f"  /CRITERIA MINEIGEN(1) ITERATE(25)\n"
            f"  /EXTRACTION {p.get('extraction', 'PC')}\n"
            f"  /ROTATION {p.get('rotation', 'VARIMAX')}\n"
            f"  /METHOD=CORRELATION.")


def logistic(p):
    """Binary (LOGISTIC REGRESSION) or ordinal (PLUM) logistic regression.

    ``factors`` are categorical predictors, ``covariates`` continuous ones.
    When neither is given, ``ivs`` are treated as covariates. ``ivs`` are
    always included in the model.
    """
    dv, ivs = p["dv"], p.get("ivs", "")
    factors, covariates = p.get("factors", ""), p.get("covariates", "")
    if p.get("dv_type") == "ordinal":
        covariates = _join(covariates, " ".join(w for w in _words(ivs) if w not in _words(factors)))
        factors = _join(factors)
        if not factors and not covariates:
            raise SPSSError("Ordinal logistic regression needs at least one predictor.")
        head = f"PLUM {dv}" + (f" BY {factors}" if factors else "") + (f" WITH {covariates}" if covariates else "")
        return (f"{head}\n"
                f"  /LINK=LOGIT\n"
                f"  /PRINT=FIT PARAMETER SUMMARY TPARALLEL.")
    predictors = _join(ivs, factors, covariates)
    if not predictors:
        raise SPSSError("Binary logistic regression needs at least one predictor.")
    categorical = f"\n  /CATEGORICAL={_join(factors)}" if _join(factors) else ""
    return (f"LOGISTIC REGRESSION VARIABLES {dv}\n"
            f"  /METHOD=ENTER {predictors}{categorical}\n"
            f"  /PRINT=GOODFIT CI(95) SUMMARY\n"
            f"  /CRITERIA=PIN(0.05) POUT(0.10) ITERATE(20) CUT(0.5).")


def nonparametric(p):
    test = p["test"]
    missing = "\n  /MISSING SCOPE=ANALYSIS USERMISSING=EXCLUDE."
    if test == "mann_whitney":
        return f"NPTESTS\n  /INDEPENDENT TEST ({p['dv']}) GROUP ({p['group']}) MANN_WHITNEY" + missing
    if test == "kruskal_wallis":
        return f"NPTESTS\n  /INDEPENDENT TEST ({p['dv']}) GROUP ({p['group']}) KRUSKAL_WALLIS(COMPARE=PAIRWISE)" + missing
    variables = _words(p["variables"])
    if test == "wilcoxon":
        if len(variables) != 2:
            raise SPSSError("Wilcoxon signed-rank test requires exactly two variables.")
        return f"NPTESTS\n  /RELATED TEST({' '.join(variables)}) WILCOXON" + missing
    if len(variables) < 3:
        raise SPSSError("Friedman test requires at least three variables; use wilcoxon for two.")
    return f"NPTESTS\n  /RELATED TEST({' '.join(variables)}) FRIEDMAN(COMPARE=PAIRWISE)" + missing


def glm(p):
    return (f"UNIANOVA {p['dv']} BY {p['factors']}\n"
            f"  /METHOD=SSTYPE(3)\n"
            f"  /INTERCEPT=INCLUDE\n"
            f"  /PLOT=PROFILE({p['factors']}) TYPE=LINE ERRORBAR=CI MEANREFERENCE=NO\n"
            f"  /PRINT=ETASQ DESCRIPTIVE HOMOGENEITY\n"
            f"  /CRITERIA=ALPHA(.05).")


def mixed(p):
    return (f"MIXED {p['dv']} BY {p['fixed']}\n"
            f"  /FIXED={p['fixed']} | SSTYPE(3)\n"
            f"  /RANDOM=INTERCEPT | SUBJECT({p['random_subject']}) COVTYPE(VC)\n"
            f"  /METHOD=REML\n"
            f"  /PRINT=SOLUTION TESTCOV.")


def survival(p):
    status = f"{p['status']}({p.get('status_value', '1')})"
    if p.get("group"):
        return (f"KM {p['time']} BY {p['group']}\n"
                f"  /STATUS={status}\n"
                f"  /PRINT TABLE MEAN\n"
                f"  /PLOT SURVIVAL\n"
                f"  /TEST LOGRANK BRESLOW TARONE\n"
                f"  /COMPARE OVERALL POOLED.")
    return (f"COXREG {p['time']}\n"
            f"  /STATUS={status}\n"
            f"  /METHOD=ENTER {p['covariates']}\n"
            f"  /PRINT=CI(95) BASELINE\n"
            f"  /PLOT SURVIVAL HAZARD.")


def roc(p):
    return (f"ROC {p['test_var']} BY {p['state_var']}({p.get('state_value', '1')})\n"
            f"  /PLOT=CURVE(REFERENCE)\n"
            f"  /PRINT=SE COORDINATES\n"
            f"  /CRITERIA=CUTOFF(INCLUDE) TESTPOS(LARGE) DISTRIBUTION(FREE) CI(95)\n"
            f"  /MISSING=EXCLUDE.")


def cluster(p):
    method = p.get("method", "kmeans")
    variables, k = p["variables"], p.get("n_clusters", 3)
    if method == "kmeans":
        return (f"QUICK CLUSTER {variables}\n"
                f"  /MISSING=LISTWISE\n"
                f"  /CRITERIA=CLUSTER({k}) MXITER(100) CONVERGE(0)\n"
                f"  /METHOD=KMEANS(NOUPDATE)\n"
                f"  /SAVE CLUSTER DISTANCE\n"
                f"  /PRINT INITIAL ANOVA CLUSTER DISTANCE.")
    if method == "hierarchical":
        return (f"CLUSTER {variables}\n"
                f"  /METHOD=WARD\n"
                f"  /MEASURE=SEUCLID\n"
                f"  /PLOT=DENDROGRAM\n"
                f"  /PRINT=CLUSTER(2,{k}) SCHEDULE\n"
                f"  /SAVE=CLUSTER({k}).")
    number = f"FIXED={k}" if "n_clusters" in p else "AUTO 15 BIC"
    return (f"TWOSTEP CLUSTER\n"
            f"  /CONTINUOUS VARIABLES={variables}\n"
            f"  /DISTANCE LIKELIHOOD\n"
            f"  /NUMCLUSTERS {number}\n"
            f"  /PRINT IC COUNT SUMMARY.")


def discriminant(p):
    low, high = _words(p.get("groups", "1 2"))
    return (f"DISCRIMINANT\n"
            f"  /GROUPS={p['group']}({low},{high})\n"
            f"  /VARIABLES={p['variables']}\n"
            f"  /ANALYSIS ALL\n"
            f"  /METHOD=WILKS\n"
            f"  /ROTATE=UNRAW\n"
            f"  /HISTOGRAM\n"
            f"  /STATISTICS=MEAN STDDEV COEFF RAW CORR TABLE CROSSVALID\n"
            f"  /PLOT=COMBINED\n"
            f"  /CLASSIFY=NONMISSING POOLED.")


def curve(p):
    return (f"CURVEFIT\n"
            f"  /VARIABLES={p['y']} WITH {p['x']}\n"
            f"  /CONSTANT\n"
            f"  /MODEL={p.get('models', 'LINEAR QUADRATIC CUBIC EXPONENTIAL S')}\n"
            f"  /PLOT FIT.")


def tree(p):
    return (f"TREE {p['target']} BY {p['predictors']}\n"
            f"  /TREE DISPLAY=TOPDOWN NODES=STATISTICS BRANCHSTATISTICS=YES\n"
            f"  /PRINT MODELSUMMARY CLASSIFICATION RISK\n"
            f"  /METHOD TYPE={p.get('method', 'CHAID')}\n"
            f"  /GROWTHLIMIT MAXDEPTH=3\n"
            f"  /SAVE NODEID PREDVAL.")


def explore(p):
    by = f" BY {p['group']}" if p.get("group") else ""
    compare = "\n  /COMPARE GROUPS" if by else ""
    total = "\n  /NOTOTAL" if by else ""
    return (f"EXAMINE VARIABLES={p['variables']}{by}\n"
            f"  /PLOT BOXPLOT HISTOGRAM NPPLOT{compare}\n"
            f"  /STATISTICS DESCRIPTIVES EXTREME\n"
            f"  /CINTERVAL 95\n"
            f"  /MISSING LISTWISE{total}.")


def means_compare(p):
    return (f"MEANS TABLES={p['dv']} BY {p['group']}\n"
            f"  /CELLS=MEAN STDDEV COUNT\n"
            f"  /STATISTICS ANOVA.")


def normality_test(p):
    return (f"EXAMINE VARIABLES={p['variables']}\n"
            f"  /PLOT NPPLOT\n"
            f"  /STATISTICS DESCRIPTIVES\n"
            f"  /MISSING LISTWISE.")


def levenes_test(p):
    return (f"ONEWAY {p['dv']} BY {p['group']}\n"
            f"  /STATISTICS HOMOGENEITY WELCH.")


BUILDERS = {
    "descriptives": descriptives, "frequency": frequency, "ttest": ttest,
    "anova": anova, "correlation": correlation, "regression": regression,
    "crosstab": crosstab, "reliability": reliability, "factor": factor,
    "logistic": logistic, "nonparametric": nonparametric, "glm": glm,
    "mixed": mixed, "survival": survival, "roc": roc, "cluster": cluster,
    "discriminant": discriminant, "curve": curve, "tree": tree,
    "explore": explore, "means_compare": means_compare,
    "normality_test": normality_test, "levenes_test": levenes_test,
}


def build(kind, params):
    return BUILDERS[kind](params)
