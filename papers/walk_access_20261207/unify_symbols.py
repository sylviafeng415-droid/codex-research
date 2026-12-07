"""Author-approved notation-only transformation of the fixed-5 manuscript."""
from pathlib import Path
import re,json,hashlib

TABLES=r"""表3 集合与索引

| 符号 | 定义 |
|---|---|
| $I,\ S$ | 学生集合与学校集合，索引分别为i与s |
| $G(\bar d),\ g$ | 给定个人走行上限下的候选学生组集合及学生组，g为I的子集 |
| $H,\ h$ | 候选站点布局集合及布局；每个布局包含站点位置和全部学生分配 |
| $B_h,\ j$ | 布局h中的上车点集合及上车点编号 |
| $R_h,\ r$ | 布局h下的全部可行路线集合及路线 |
| $I_{hr}$ | 布局h下路线r服务的学生集合 |
| $B_{hr},\ S_{hr}$ | 路线r实际访问的上车点集合与学校集合 |
| $E_{hr}$ | 路线中连续访问节点形成的有向路段集合 |
| $P,\ \pi$ | 算法保留的完整候选方案集合及一个完整方案 |

表4 输入参数

| 符号 | 定义与单位 |
|---|---|
| $n$ | 学生总人数，178人 |
| $\boldsymbol a_i,\ \boldsymbol o_s$ | 学生住宅与代理学校坐标，单位m |
| $s(i)$ | 学生i所属学校 |
| $u_i,\ v$ | 学生走行速度(m/s)与车辆行驶速度(km/h) |
| $q,\ \bar k$ | 车辆容量25人、可用车辆数量上限178辆 |
| $\bar d,\ \bar t$ | 个人最大走行距离(m)、线路最大运行时间30 min |
| $f,\ c$ | 固定车次成本100元/车次、里程成本5元/km |
| $\beta,\ \alpha$ | 时间成本系数0.5元/(人·min)、走行相对乘车时间权重1 |
| $\lambda$ | 布局生成权重，取0或0.25，单位(人·min)⁻¹ |
| $a_0,\ a_1$ | 固定与逐人上客服务时间，19 s、2.6 s/人 |
| $d_0,\ d_1$ | 固定与逐人下客服务时间，29 s、1.9 s/人 |

表5 决策变量

| 符号 | 定义与取值 |
|---|---|
| $\boldsymbol p_g$ | 候选学生组g的共同站址，二维连续变量 |
| $z_g$ | 是否选择学生组g，取0或1 |
| $y_h$ | 是否选择布局h，取0或1 |
| $x_{hr}$ | 是否使用布局h下的路线r，取0或1 |
| $e_{i1},\ e_{i2}$ | 固定学生组选址线性规划中的非负绝对值辅助变量，单位m |

表6 布局与路线计算量

| 符号 | 定义与单位 |
|---|---|
| $j(i,h),\ \boldsymbol p_{ih}$ | 布局h给学生i分配的上车点编号与坐标 |
| $n_j,\ n_{shr}$ | 上车点人数、路线r送至学校s的人数 |
| $\delta_{jhr}$ | 路线r是否访问上车点j的0-1覆盖常量 |
| $d(a,b),\ t(a,b)$ | 两点曼哈顿距离(m)、车辆行驶时间(min) |
| $w_g,\ w_{ih}$ | 组内最小走行总时间(人·min)、学生走行时间(min) |
| $\ell_{hr},\ t_{hr}$ | 路线行驶里程(km)、运行时间(min) |
| $t^{\mathrm a}_{jhr},\ t^{\mathrm d}_{shr}$ | 到达上车点、学校下客完成的相对时刻(min) |
| $b_{ihr},\ \tau_{ihr}$ | 学生乘车含服务时间、总出行时间(min) |
| $C_{hr}$ | 路线运营成本(元) |
| $k,\ \ell,\ C,\ J$ | 实际用车数、车队里程(km)、运营成本(元)、联合目标值(元) |

大写英文字母表示集合，小写索引依次表示学生、学校、学生组、布局、上车点及路线。横线表示参数上限；粗体表示二维位置向量。学校坐标按所属学生住宅坐标分量的中位数确定。上标a与d分别表示到达和下客完成的时刻标签，不表示幂次。站址在选站阶段为连续决策，进入路线搜索后固定。计算量由布局和访问顺序求得，不作为额外独立决策变量。

H回答“有哪些完整选站方案”，Bₕ回答“某个方案需要服务哪些上车点”，Rₕ回答“这些点可以怎样组织成可行路线”。一条路线可以只服务部分站点，所选若干路线共同覆盖整个布局。

"""

FORMULAS=[
r"d(\boldsymbol a,\boldsymbol b)=|a_1-b_1|+|a_2-b_2|",
r"d(\boldsymbol a_i,\boldsymbol p_g)\leq\bar d,\quad w_i^g=\frac{d(\boldsymbol a_i,\boldsymbol p_g)}{60u_i},\quad i\in g",
r"t(\boldsymbol a,\boldsymbol b)=\frac{60d(\boldsymbol a,\boldsymbol b)}{1000v},\quad v=30",
r"\max_{i\in g}\eta_i-\min_{i\in g}\eta_i\leq2\bar d,\quad \max_{i\in g}\zeta_i-\min_{i\in g}\zeta_i\leq2\bar d",
r"w_g=\min_{\boldsymbol p_g}\sum_{i\in g}\frac{d(\boldsymbol a_i,\boldsymbol p_g)}{60u_i},\quad d(\boldsymbol a_i,\boldsymbol p_g)\leq\bar d,\quad i\in g",
r"\sum_{g\in G(\bar d):i\in g}z_g=1,\quad i\in I,\quad z_g\in\{0,1\}",
r"\min\sum_{g\in G(\bar d)}(1+\lambda w_g)z_g,\quad \lambda\in\{0,0.25\}",
r"t_{hr}=\sum_{(a,b)\in E_{hr}}t(a,b)+\sum_{j\in B_{hr}}\frac{a_0+a_1n_j}{60}+\sum_{s\in S_{hr}}\frac{d_0+d_1n_{shr}}{60}",
r"b_{ihr}=t^{\mathrm d}_{s(i),hr}-t^{\mathrm a}_{j(i,h),hr},\quad \tau_{ihr}=w_{ih}+b_{ihr}",
r"C_{hr}=f+c\ell_{hr}",
r"\min J=\sum_{h\in H}\sum_{r\in R_h}\left[C_{hr}+\beta\sum_{i\in I_{hr}}(b_{ihr}+\alpha w_{ih})\right]x_{hr}",
r"\sum_{h\in H}y_h=1",
r"\sum_{r\in R_h}\delta_{jhr}x_{hr}=y_h,\quad j\in B_h,\quad h\in H",
r"\sum_{r\in R_h}x_{hr}\leq\bar k y_h,\quad h\in H",
r"y_h\in\{0,1\},\quad x_{hr}\in\{0,1\}",
r"\sum_{j\in B_{hr}}n_j\leq q,\quad t_{hr}\leq\bar t,\quad r\in R_h",
r"J=C+\beta\sum_{i\in I}(b_i+\alpha w_i),\quad C=fk+c\ell",
r"p_{\mathrm{acc}}=\min\{1,\exp[-(J^\prime-J)/\theta_m]\}",
r"\theta_m=\theta_0(0.002)^{m/(m_{\max}-1)},\quad \theta_0=\max\{\theta_{\min},0.03|J_0|\}",
r"J^*(\bar d)=\min_{\pi\in P:\,\max_i d(\boldsymbol a_i,\boldsymbol p_i^\pi)\leq\bar d}J(\pi)",
]

STATS=r"""

为使结果口径与模型符号对应，对选中方案省略学生时间的布局、路线下标。实际用车数、车队里程、平均每车成本和容量利用率为：

$$
k=\sum_{h\in H}\sum_{r\in R_h}x_{hr},\quad \ell=\sum_{h\in H}\sum_{r\in R_h}\ell_{hr}x_{hr},\quad \bar C=\frac{C}{k},\quad \rho=\frac{n}{qk}\qquad (21)
$$

容量利用率ρ以比例计算，结果表中乘100%表示。令dᵢ为学生实际走行距离，τᵢ＝wᵢ＋bᵢ；全体学生平均与最大指标定义为：

$$
d_i=d(\boldsymbol a_i,\boldsymbol p_i),\quad \bar d_{\mathrm w}=\frac1n\sum_{i\in I}d_i,\quad d_{\mathrm w}^{\max}=\max_{i\in I}d_i\qquad (22)
$$

$$
\bar b=\frac1n\sum_{i\in I}b_i,\quad b^{\max}=\max_{i\in I}b_i,\quad \bar\tau=\frac1n\sum_{i\in I}\tau_i,\quad \tau^{\max}=\max_{i\in I}\tau_i\qquad (23)
$$

以j(i)表示最终方案给学生分配的上车点，示性函数在条件成立时取1，否则取0。门到门与集合站学生人数分别为：

$$
n_{\mathrm d}=\sum_{i\in I}\mathbf1\{n_{j(i)}=1\},\quad n_{\mathrm c}=\sum_{i\in I}\mathbf1\{n_{j(i)}\geq2\},\quad n_{\mathrm d}+n_{\mathrm c}=n\qquad (24)
$$

同一学生相对0 m基准的时间增量及增时超过阈值ε的学生人数定义为：

$$
\Delta\tau_i(\bar d)=\tau_i(\bar d)-\tau_i(0),\quad n_{>\varepsilon}(\bar d)=\sum_{i\in I}\mathbf1\{\Delta\tau_i(\bar d)>\varepsilon\}\qquad (25)
$$

本研究分别采用ε＝3 min和5 min，分位数按归档逐生增量采用线性插值计算。集合站学生按共站人数判断，可以包含实际走行距离为零的学生；全部走行均值均包含零走行学生。
"""

def apply(s):
    assert '表3 主要符号及定义' in s
    # Preserve all result values while moving table references consistently.
    s=re.sub(r'表(\d+)',lambda m:'表'+str(int(m.group(1))+3) if int(m.group(1))>=4 else m.group(),s)
    s=s.replace('表12—10','表12—13') # range's second endpoint is not prefixed by 表
    start=s.index('表3 主要符号及定义');end=s.index('### 1.3',start)
    s=s[:start]+TABLES+s[end:]
    blocks=list(re.finditer(r'\$\$\s*\n(.*?)\n\$\$',s,re.S));assert len(blocks)==20
    for m,formula,num in reversed(list(zip(blocks,FORMULAS,range(1,21)))):
        s=s[:m.start()]+'$$\n'+formula+r'\qquad ('+str(num)+')\n$$'+s[m.end():]
    replacements={
    '设住宅坐标为aᵢ＝(xᵢ,yᵢ)':'设住宅坐标为aᵢ＝(aᵢ₁,aᵢ₂)，共同站址记为p_g',
    '均不得超过R':'均不得超过走行上限d̄',
    '组人数不超过Q':'组人数不超过车辆容量q',
    '令ηᵢ＝xᵢ＋yᵢ、ζᵢ＝xᵢ－yᵢ':'令ηᵢ＝aᵢ₁＋aᵢ₂、ζᵢ＝aᵢ₁－aᵢ₂',
    '均不超过2R':'均不超过2d̄',
    '非负变量eᵢˣ、eᵢʸ':'非负变量eᵢ₁、eᵢ₂',
    '二者之和不超过R':'二者之和不超过d̄',
    '1/(60vᵢ)':'1/(60uᵢ)',
    '上客服务时间为(19＋2.6qⱼ)/60 min；每所学校下客服务时间为(29＋1.9mₛₕᵣ)/60 min，其中mₛₕᵣ为该车送至学校s的人数':'上客服务时间为(a₀＋a₁nⱼ)/60 min；每所学校下客服务时间为(d₀＋d₁nₛₕᵣ)/60 min，其中nₛₕᵣ为该车送至学校s的人数。服务参数a₀＝19 s、a₁＝2.6 s/人、d₀＝29 s、d₁＝1.9 s/人',
    '时刻Tₛₕᵣ减去该生上车点到达时刻Pⱼₕᵣ':'时刻tᵈₛₕᵣ减去该生上车点到达时刻tᵃⱼₕᵣ',
    'ℛₕ':'Rₕ',
    '定义路线联合成本如式(10)':'先按式(10)定义路线运营成本，再在总目标中加入学生时间成本',
    '总接载人数不超过Q':'总接载人数不超过q',
    '本轮F＝100、c＝5、β＝0.5、ω＝1':'本轮f＝100、c＝5、β＝0.5、α＝1',
    '不超过2R时连边':'不超过2d̄时连边',
    '初温为max(1,0.03|J₀|)，迭代温度按式(19)衰减':'以m表示邻域尝试序号，m_max＝5000，m＝0,…,m_max－1。温度采用θ_m，初温下限θ_min＝1元，与目标值具有相同量纲；初温和温度递减按式(19)计算',
    '对政策上限R':'对政策上限d̄',
    '随R扩大':'随d̄扩大',
    '随R增加':'随d̄增加',
    '速度、Q、H、成本权重':'速度、q、t̄、成本权重',
    'Q＝25人':'q＝25人',
    'H＝30 min':'t̄＝30 min',
    'F＝100元':'f＝100元',
    'ω＝1':'α＝1',
    '上客19＋2.6q秒，下客29＋1.9m秒':'上客19＋2.6nⱼ秒，下客29＋1.9nₛₕᵣ秒',
    '平均每车成本为C/K；容量利用率为178/(25K)':'平均每车成本为C/k；容量利用率为178/(25k)',
    '本次文稿修订未额外运行路径优化或生成新需求样本':'本次文稿修订只统一数学符号、补全统计口径，未额外运行路径优化或生成新需求样本',
    }
    for a,b in replacements.items():s=s.replace(a,b)
    # Render newly introduced prose math as editable inline formulas.
    for a,b in [
      ('共同站址记为p_g',r'共同站址记为$\boldsymbol p_g$'),
      ('m_max',r'$m_{\max}$'),('θ_m',r'$\theta_m$'),('θ_min',r'$\theta_{\min}$')]:
        s=s.replace(a,b)
    s=s.replace('### 3.2 九档走行上限下的总体结果',STATS+'\n### 3.2 九档走行上限下的总体结果')
    assert '20元' not in s and r'\mathcal' not in s
    assert all(token not in s for token in ['𝒢','𝒥','ℛ','𝓗','ω','ξₕ','F＝','Q＝','H＝','C/K','25K'])
    return s

if __name__=='__main__':
    o=Path(__file__).resolve().parent
    src=o/'previous_versions/24ec77d/考虑走行距离约束的通学公交混合接送优化_修订稿.md'
    s=apply(src.read_text());out=o/'考虑走行距离约束的通学公交混合接送优化_修订稿.md';out.write_text(s)
    (o/'equations.json').write_text(json.dumps([m.group(1).split(r'\qquad (')[0] for m in re.finditer(r'\$\$\s*\n(.*?)\n\$\$',s,re.S)],ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(sha256=hashlib.sha256(out.read_bytes()).hexdigest(),formulas=25,tables=13)))
