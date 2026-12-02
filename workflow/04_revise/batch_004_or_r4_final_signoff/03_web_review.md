# Round 4 Final Submission Sign-Off Check — db7f1c1

**Editorial verdict: minor_revision.** The remaining format item **R3-P1-1 is closed**, the figure and editorial polish is satisfactory, and the empirical results show no numerical regression. However, the newly added iterative-curvature argument in **EC.2.2 introduces one localized P1 proof defect**. It has a direct repair, detailed below. One optional P2 wording clarification remains in Table EC.5.

The final counts are **P0 = 0, P1 = 1, P2 = 1**. The earlier Round 3 scientific closures stand; the new P1 concerns the additional Round 4 proof paragraph.

I checked the supplied 41-page main manuscript and 16-page companion, including all 57 rendered pages, the targeted mathematical changes, figure typography, table placement, and internal references. This is a review of the compiled manuscripts; it does not constitute execution of the replication archive. main_or(5).pdf ecompanion_or(5).pdf

## 1. R3-P1-1: closed

| Required correction | Direct finding in the revised PDFs | Status |
| --- | --- | --- |
| Introduction contains no equations or mathematical notation | §1 is now prose-only. The notation paragraph has been removed from the Introduction, and numerical findings are expressed in prose. | **Closed** |
| Notation begins §2 | “Notation.” appears under the §2 heading on main p. 6. The rendered matrix infinity-norm definition includes the required absolute values. | **Closed** |
| Companion notation pointer updated | EC p. 1 directs readers to notation introduced at the beginning of §2. | **Closed** |
| Figure 1 relocated outside the Introduction | Figure 1 appears on main p. 11, within §3. Its schematic, caption, and surrounding text fit cleanly. | **Closed** |
| Main tables collected after References | References occupy pp. 36–39. The “Tables” section begins on p. 40: Tables 1–2 are on p. 40 and Tables 3–5 on p. 41. | **Closed** |
| Abstract and title-page metadata | The abstract is one paragraph and **196 words**, including “certainty equivalence **can** underestimate deployed cost.” Lengthy Manuscript category, review area, subject classifications, keywords, and companion pointer are present. | **Closed** |
| Page allowance and cross-references | The manuscript remains within the Lengthy Manuscript allowance. Internal links and citation destinations remain intact after relocation. | **Closed** |

**Two pagination details should be recorded accurately.** The Introduction continues into the upper portion of **p. 6**, before §2 begins. Also, **§7.3 Code and Data Accessibility appears at the top of p. 36**, immediately before References; the main prose therefore does not end entirely on p. 35.

Neither detail creates a submission problem. Even counting every page touched by main content through p. 36, plus the two table pages, gives a conservative **38 pages excluding reference-only pages**, within the 40-page Lengthy Manuscript limit. The 16-page companion also remains shorter than the main manuscript. [pubsonline.informs.org](https://pubsonline.informs.org/page/opre/submission-guidelines?utm_source=chatgpt.com)

## 2. Polish and protocol updates

### P2-01: figure typography and layout — closed

The following are measurements of embedded text in the **compiled PDF**, rather than font settings in a plotting script:

| Figure | Main PDF page | Smallest ordinary label, legend, or annotation |
| --- | --- | --- |
| Figure 1 | 11 | **8.551 pt** |
| Figure 2 | 28 | **8.244 pt** |
| Figure 3 | 31 | **8.511 pt** |
| Figure 4 | 33 | **8.283 pt** |

All ordinary figure text meets the requested **8.2 pt** threshold. Mathematical superscripts and subscripts are naturally smaller.

The rendered figures show **no obscured labels, clipping, or text collisions**. Figure 1’s cached-parent/fewer-right-hand-sides qualification remains readable. Figure 2’s revised “8 Independent 3D Networks” heading is clear. Figure 3’s enlarged legend fits, and Figure 4 preserves readable interval labels and filled/hollow goodness-of-fit semantics. main_or(5).pdf

### P2-02: reproducibility particulars — closed in substance

Table EC.5, EC p. 14, now provides the requested concrete particulars:

- Numerical cost ranges for the 3D, fulfillment, cliff, and 2D studies.
- The mean-preserving bounded two-point Bernoulli observation-noise specification and noise scales.
- Episode-reset distributions.
- Transition-MAP tolerances, **ftol = 10⁻¹³ and gtol = 10⁻⁹**.
- Fiedler eigensolver tolerance, **10⁻⁵**, with at most **1,500 iterations**.
- A clear distinction between numerical tolerances and the operational certificate-width target.
- Software and threading information, a truthful statement of unavailable historical CPU/RAM identifiers, and the anonymized-archive pointer.

The expanded table fits on its page without clipping or footer interference. The hardware-provenance qualification appropriately describes the available records.

One small consistency edit remains in the table’s logging-budget sentence, discussed in §5 below. This does not reopen the substantive reproducibility request. ecompanion_or(5).pdf

### P2-03: residual phrasing — closed

All five targeted expressions have been repaired:

| Location | Verified revised wording or treatment |
| --- | --- |
| Main §5.1, p. 21 | Presents the convex-majorant relaxation directly, without the previous revision-oriented “Rather than claiming…” construction. |
| Figure 2(a), p. 28 | “8 Independent 3D Networks.” |
| EC.4, p. 12 | “Finite-precision scope:”. |
| Table EC.5, p. 14 | “recorded confirmation run.” |
| EC.6, p. 15 | “confirmation-cohort width reduction.” |

The focused scan found no dangling ?? references, TODO/FIXME/TBD markers, obvious code-agent notes, or residual revision instructions.

### Other precision updates

| Update | Finding | Disposition |
| --- | --- | --- |
| **Table EC.2 rounded diagnostics** | Caption now explicitly identifies **four-decimal rounded fitted-witness diagnostics**. The reported maxima are consistent with the table and remain below the declared caps. | **Closed** |
| **2D active/passive accounting** | Main p. 29 correctly states **240,000 environment steps per arm per network**. EC.6, p. 15, reports **213,244–225,889 passive transitions logged by the active arm** after exploration overhead. | **Substantively closed; optional table wording remains** |
| **Abstract qualifier** | “can underestimate” is present; the independently checked word count is 196. | **Closed** |
| **Value-space contraction fallback** | Main §5.2–5.3 and EC.3.2 consistently describe the multiplicative contraction, failure branch, and separate one-step fallback. | **Closed; mathematical check below** |
| **Prior-restricted iterative-curvature proof** | The intended distinction from the full-sublevel enclosure is now explicit, but the added proof contains two linked mathematical errors. | **One new P1** |

## 3. New required correction: R4-P1-01 — the added T07 proof

**Location:** main p. 18, Theorem 4 continuation; **EC.2.2, bottom of p. 7 through the opening of p. 8**.

The earlier approximate-MAP argument based on the outer Euclidean radius and the shifted quadratic remains valid. The problem is confined to the newly added paragraph establishing coverage for the implemented iterative curvature refinement.

I count the following as **one P1 proof-correctness group**, because both errors occur in the same argument and admit a single local repair. ecompanion_or(5).pdf

### A. The candidate-ellipsoid span uses the wrong transpose

The manuscript defines its precision factor and ellipsoid using

$$
L^\top L=M,
\qquad
\|L(\theta-\tilde\theta)\|_2\le R.
$$

For this convention, the support function in direction $v$ is

$$
\sup_{\|Ld\|_2\le R}|v^\top d|
=
R\|L^{-\top}v\|_2.
$$

The new paragraph instead prints $L_{\rm cand}^{-1}$ in the candidate logit-span formula. It should read

$$
\boxed{
\delta_{{\rm ell},i}
=
R_{\rm cand}\max_{j,u}
\left\|
L_{\rm cand}^{-\top}
\bigl(\phi(i,j)-\phi(i,u)\bigr)
\right\|_2.
}
$$

The distinction matters for a triangular Cholesky factor. For example,

$$
L=
\begin{pmatrix}
1&2\\
0&1
\end{pmatrix},
\qquad
v=(1,0)^\top,
$$

gives

$$
\|L^{-1}v\|_2=1,
\qquad
\|L^{-\top}v\|_2=\sqrt5.
$$

Thus the printed expression can understate the candidate ellipsoid’s logit span. This is a correctness issue in the stated acceptance condition.

### B. The integrated curvature factor does not imply pointwise Hessian domination

At the bottom of EC p. 7, the proof concludes that

$$
-\nabla^2 g_T(\theta(s))
\succeq
L_{\rm cand}L_{\rm cand}^{\top}
$$

throughout the initial ray segment.

The factor order conflicts with the manuscript’s $L^\top L$ convention. More fundamentally, the acceptance condition using

$$
c_i\le\psi_{\rm sc}(-\delta_i)
$$

supports an **integrated second-order remainder bound**. It does not imply the displayed pointwise Hessian bound.

A scalar example makes this distinction explicit. For

$$
A(x)=\log(1+e^x),
$$

a displacement from $4$ to $5$ has logit span $1$, but

$$
\frac{A''(5)}{A''(4)}
\approx0.376389
<
\psi_{\rm sc}(-1)
=
\frac{2}{e}
\approx0.735759.
$$

Consequently, the claimed pointwise implication is false even in one dimension. Correcting the matrix transpose alone would leave this second error unresolved.

### Direct repair of the proof

The intended ray argument can be retained. Use one convention throughout:

$$
L_c^\top L_c
=
\Lambda_0+\sum_i c_i n_i H_i,
\qquad
H_i=\operatorname{Cov}_{p_{\tilde\theta,i}}(\phi_i),
$$

and correct the candidate-span expression to $L_c^{-\top}$.

For a point $\theta$ allegedly outside the candidate ellipsoid, let

$$
d_*=t_*(\theta-\tilde\theta),
\qquad
\|L_cd_*\|_2=R_c,
\qquad
0<t_*<1.
$$

Both the prior-ball and candidate-ellipsoid span bounds apply at this first boundary crossing. Apply the **integrated self-concordant remainder bound directly**, retaining the exact quadratic prior:

$$
\begin{aligned}
g_T(\tilde\theta)-g_T(\tilde\theta+d_*)
&\ge
\frac12d_*^\top
\left(\Lambda_0+\sum_i c_i n_iH_i\right)d_*
-h^\top d_*\\
&\ge
\frac12R_c^2-a_cR_c\\
&=\bar\tau_T,
\end{aligned}
$$

where

$$
h=\nabla g_T(\tilde\theta),
\qquad
a_c=\|L_c^{-\top}h\|_2.
$$

The manuscript’s subsequent concavity step then gives

$$
g_T(\hat\theta_{\rm MAP})-g_T(\theta)
\ge
g_T(\tilde\theta)-g_T(\theta)
\ge
\frac{\bar\tau_T}{t_*}
>
\bar\tau_T,
$$

contradicting membership in the prior-restricted sublevel.

This establishes the intended result without the false pointwise Hessian assertion. The prior-ball span itself is valid, including when $\tilde\theta$ lies outside the declared prior ball.

**Required action:** correct the inverse transpose and replace the pointwise-Hessian sentence with the integrated-remainder argument. Keep the precision-factor convention consistent with the implementation. The PDFs alone do not establish whether the printed transpose error also occurs in code; the proof correction itself does not imply an experiment rerun.

## 4. T13 value-space contraction fallback: signed off

The revised fallback is consistent across **main pp. 23–25** and **EC.3.2, pp. 10–11**:

- The desirability-space verification remains the first branch.
- On failure or underflow, the solver evaluates the value-space Bellman defect.
- With positive optimistic sums and
$\epsilon_{\rm fl}=\eta_{\max}/q_{\min}<0.5$, it returns the multiplicatively contracted value.
- A failed multistep branch returns $-\infty$.
- The separate one-step bound is invoked when no multistep lower-support table is available.

The contraction also passes an independent mathematical check. In the zero-terminal normalization, the weak-dual evaluation implies

$$
V-\eta_{\max}\mathbf1\le T^*V,
$$

where $T^*$ is the true KL Bellman operator. Set

$$
\alpha=1-\frac{\eta_{\max}}{q_{\min}}.
$$

Using concavity of $T^*$ and $T^*0=q^*\ge q_{\min}\mathbf1$,

$$
\begin{aligned}
T^*(\alpha V)
&\ge \alpha T^*V+(1-\alpha)T^*0\\
&\ge \alpha V+
\frac{\eta_{\max}^2}{q_{\min}}\mathbf1\\
&\ge \alpha V.
\end{aligned}
$$

Thus $\alpha V$ is a valid Bellman subsolution; adding back the terminal constant yields the stated lower bound. **No further issue is counted for this update.** ecompanion_or(5).pdf

## 5. One optional P2: propagate the corrected 2D budget into Table EC.5

**Location:** EC p. 14, Table EC.5, “Logging Protocol.”

The table still groups fulfillment and the 2D arms under “$T=240{,}000$” immediately after introducing $T$ as a number of transitions. This can be read as claiming 240,000 logged transitions in the active 2D arm, whereas the main text and EC.6 now correctly distinguish environment steps from logged passive transitions.

A sufficient replacement is:

> Fulfillment logs $T=240{,}000$ passive transitions per network. Each 2D arm receives 240,000 environment steps per network; the active arm logs 213,244–225,889 passive transitions after exploration overhead (EC.6).

This is **one optional P2 consistency edit**. The principal experimental discussion already discloses the distinction, so it does not create a P1 fairness or empirical-validity problem. ecompanion_or(5).pdf

## 6. Final visual, editorial, and regression disposition

The completed rendered-page scan supports submission readiness on the format and presentation track:

- **Main Tables 1–5** are complete and readable on pp. 40–41, with no split rows or detached captions.
- **Tables EC.1–EC.5** fit cleanly on EC pp. 13–14, including the expanded protocol table.
- Internal-reference checks found **no invalid destinations**. All **43 main-paper** and **9 companion** bibliography destinations are used.
- Anonymous title pages and document metadata remain clean.
- The reported numerical entries in **Main Tables 2–5 and Tables EC.1–EC.4** are unchanged from the Round 3 PDFs.

The panel is **aligned**: format, visuals, and empirical reporting pass; the added T07 proof requires the bounded correction above. The optional Table EC.5 wording can be completed in the same pass. No new research direction or additional experiment is requested.

YAML

`verdict: minor_revision
P0_count: 0
P1_count: 1
P2_count: 1
new_direction_proposed: no
disagreement_status: aligned
goal_achieved: no`
