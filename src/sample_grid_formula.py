

from formularity_dag import InputPlaceholder, ContextPlaceholder, compute, formula_dataclass, field


@formula_dataclass
class GridParam:
    minPx: float = 10
    maxPx: float = 100
    gridNum: int = 5
    triggerType: str = "instant"
    basePos: bool = True
    leverage: float = 10
    direction: str = "L"


@formula_dataclass
class GridParamEnriched:
    basic_param: GridParam
    buyPrices: list[float] = field(default_factory=lambda: [10,20,30,40,50,60,70,80,90])
    sellPrices: list[float] = field(default_factory=lambda: [20,30,40,50,60,70,80,90,100])


@formula_dataclass
class UserParam:
    takerFeeRate: float = 0.0008
    makerFeeRate: float = 0.0004


@formula_dataclass
class Instrument:
    ctVal: float = 1
    tickSize: float = 0.0001


@formula_dataclass
class GridConfig:
    lmtCfg: float = 0.0002
    reserveBufferRatio = 1.5
    imrBufferRatio = 1.05
    K = 1.035


@formula_dataclass
class PriceLimits:
    buyLimtPrice: float = 51
    sellLimitPrice: float = 50


@formula_dataclass
class PreCreationRes:
    minInvestment: float = 100
    maxInvestment: float = 100000


@formula_dataclass
class PlacementRes:
    singleAmt: float = 10
    actualMargin: float = 60
    extraMargin: float = 40






grid_basic_param = InputPlaceholder("grid_basic_param", GridParam, "basic grid param", default_val=GridParam())

last_price = InputPlaceholder("last_price", float, "last price", default_val=99.5)

price_limits = ContextPlaceholder("price_limits", PriceLimits, "", default_val=PriceLimits())

instrument_info = ContextPlaceholder("instrument_info", Instrument, "", default_val=Instrument())

user_param = ContextPlaceholder("user_param", UserParam, "", default_val=UserParam())

investment_sz = InputPlaceholder("investment_sz", float, "", default_val=100.0)

grid_config = ContextPlaceholder("grid_config", GridConfig, "", default_val=GridConfig())

mmr_minInvestment = InputPlaceholder("mmr_minInvestment", float, "", default_val=0.005)

@compute
def mmr_by_leverage(grid_basic_param, user_param) -> float:
    return 0.05

@compute
def mmr_by_amount(investment_sz, user_param) -> float:
    return 0.05


@compute
def gridParamWithPrices(
    grid_basic_param: GridParam, 
    instrument_info: Instrument) -> GridParamEnriched:
    return GridParamEnriched(basic_param=GridParam()) 


@compute
def priceSum(gridParamWithPrices: GridParamEnriched, last_price, price_limits) -> float:
    return 100

@compute
def imrBufferRatio(grid_config) -> float:
    return 1.05


@compute
def autoReserveRatio(
    gridParamWithPrices, 
    imrBufferRatio,
    mmr_by_amount) -> float:
    return 0.6


@compute
def autoReserveRatio_minInvest(
    gridParamWithPrices,
    imrBufferRatio,
    mmr_minInvestment) -> float:
    return 0.6

@compute
def autoReserveRatio_maxInvestment(
    gridParamWithPrices,
    imrBufferRatio,
    mmr_by_leverage) -> float:
    return 0.6

@compute
def actualMargin(
    investment_sz,
    autoReserveRatio
) -> float:
    return 234


@compute
def extraMargin(
    investment_sz,
    autoReserveRatio
) -> float:
    return 50

@compute
def singleAmt(
    gridParamWithPrices, 
    actualMargin
    ) -> float:
    return 1





@compute
def minInvestment(
    priceSum,
    user_param, 
    instrument_info, 
    grid_config, 
    autoReserveRatio_minInvest
    ) -> float:
    return 10


@compute
def maxInvestment(
    priceSum,
    user_param, 
    instrument_info, 
    grid_config, 
    autoReserveRatio_maxInvestment
) -> float:
    return 100000


@compute(is_output=True)
def preCreateResult(minInvestment: float, maxInvestment: float) -> PreCreationRes:
    return PreCreationRes(minInvestment=minInvestment, maxInvestment=maxInvestment)


@compute(is_output=True)
def placementReusult(singleAmt: float, actualMargin: float, extraMargin: float) -> PlacementRes:
    return PlacementRes(singleAmt=singleAmt, actualMargin=actualMargin, extraMargin=extraMargin)