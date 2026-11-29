import math
from statistics import NormalDist

z = NormalDist().inv_cdf


# С7, разделы 3 и 9
def n_per_group(sigma: float, mde: float, alpha: float = 0.05,
                power: float = 0.8, comparisons: int = 1) -> int:
    """Необходимое количество клиентов на каждую группу."""
    za = z(1 - alpha / (2 * comparisons))
    zb = z(power)
    return math.ceil(2 * (za + zb) ** 2 * sigma ** 2 / mde ** 2)


# С7, раздел 9 и хвост 1
def mde_for_n(sigma, n, alpha=0.05, power=0.8, comparisons=1):
    """Минимальный обнаруживаемый эффект при заданном размере группы."""
    za = z(1 - alpha / (2 * comparisons))
    zb = z(power)
    return (za + zb) * sigma * (2 / n) ** 0.5


# С8, разделы 2 и 8
def diff_ci(t, c, alpha=0.05):
    """Разность средних, доверительный интервал и p-значение."""
    d = t.mean() - c.mean()
    se = (t.var() / len(t) + c.var() / len(c)) ** 0.5
    q = NormalDist().inv_cdf(1 - alpha / 2)
    p = 2 * (1 - NormalDist().cdf(abs(d / se)))
    return {"diff": d, "lo": d - q * se, "hi": d + q * se, "p": p}


# С8, раздел 8
def srm_pvalue(sizes) -> float:
    # p-значение chi2 согласия с равными долями для 2 или 3 групп
    n = sum(sizes)
    exp = n / len(sizes)
    chi2 = sum((s - exp) ** 2 / exp for s in sizes)
    if len(sizes) == 2:
        return math.erfc(math.sqrt(chi2 / 2))
    if len(sizes) == 3:
        return math.exp(-chi2 / 2)
    raise ValueError("для 4 и более групп — scipy.stats.chisquare")


# С8, разделы 5 и 8
def cuped(y, x):
    # Метрика после поправки CUPED и theta
    theta = y.cov(x) / x.var()
    return y - theta * (x - x.mean()), theta