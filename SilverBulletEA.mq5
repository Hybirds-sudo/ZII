//+------------------------------------------------------------------+
//|                                                 SilverBulletEA.mq5|
//|                      ICT Silver Bullet (NY AM window) — v1        |
//|                                                                  |
//|  Trades the 10:00-11:00 New York "Silver Bullet" window using:   |
//|    - Higher-timeframe EMA trend filter for BIAS (long/short)     |
//|    - 5-minute Fair Value Gap (FVG) entries via pending limits    |
//|    - optional liquidity-sweep confirmation                       |
//|    - fixed reward:risk target, % of account risk position sizing |
//|                                                                  |
//|  Attach to the chart of the symbol you want to trade             |
//|  (e.g. XAUUSD or USOIL). It auto-detects the symbol and its      |
//|  contract specs, so the same EA handles gold and oil.            |
//|                                                                  |
//|  *** This is a v1 framework for BACKTESTING. Prove an edge in    |
//|      the Strategy Tester before risking real money. No EA can    |
//|      guarantee profit. ***                                       |
//+------------------------------------------------------------------+
#property copyright "Built with Claude Code"
#property version   "1.00"
#property strict

#include <Trade/Trade.mqh>

//--- Allowed trade direction (lets us test long-only / short-only)
enum ENUM_TRADE_DIR
{
   DIR_BOTH       = 0,   // Both directions
   DIR_LONG_ONLY  = 1,   // Long only
   DIR_SHORT_ONLY = 2    // Short only
};

//============================ INPUTS ================================
input group "=== Session (New York time) ==="
input int    InpManualServerToNYOffset = 0;     // Manual hrs: server->NY (0 = auto DST). e.g. -7
input int    InpServerGMTOffset        = 2;     // Broker server GMT offset in WINTER (e.g. +2)
input bool   InpServerUsesDST          = true;  // Does broker shift +1h in summer? (most do)
input int    InpWindowStartHour        = 10;    // SB window START hour (NY)
input int    InpWindowStartMin         = 0;     // SB window START minute
input int    InpWindowEndHour          = 11;    // SB window END hour (NY)
input int    InpWindowEndMin           = 0;     // SB window END minute

input group "=== Bias (higher-timeframe trend) ==="
input ENUM_TIMEFRAMES InpBiasTF        = PERIOD_H1; // Trend timeframe
input int    InpEmaPeriod              = 50;    // EMA period for trend filter
input ENUM_TRADE_DIR  InpTradeDir      = DIR_BOTH; // Allowed direction (try LONG_ONLY)
input bool   InpUseTrendSlope          = true;  // Require EMA to slope WITH the trade
input int    InpSlopeBars              = 10;    // Bars to measure EMA slope over

input group "=== Entry ==="
input bool   InpUseSweepFilter         = true;  // Require a liquidity sweep before the FVG
input int    InpSweepLookback          = 12;    // Bars before pattern to check for swept liquidity

input group "=== Risk / Money management ==="
input double InpRiskReward             = 2.0;   // Reward : Risk (TP = R * stop distance)
input double InpRiskPercent            = 1.0;   // % of account balance risked per trade
input int    InpSLBufferPoints         = 20;    // Extra buffer beyond swing for the stop (points)
input bool   InpUseMinLotIfTooSmall    = false; // If calc lot < min lot, use min lot (RAISES risk)

input group "=== Trade management ==="
input bool   InpUseBreakeven           = false; // Move stop to breakeven once price runs in profit
input double InpBreakevenTriggerR       = 1.0;  // Trigger at this multiple of risk (1.0 = +1R)
input int    InpBreakevenLockPoints     = 0;    // Lock this many points of profit at breakeven

input group "=== Setup quality score ==="
input double InpMinQualityScore         = 0;    // Min score 0-100 to take a trade (0 = take all)
input int    InpAtrPeriod               = 14;   // ATR period used to normalize the score

input group "=== Filters / Execution ==="
input int    InpMaxSpreadPoints        = 0;     // Skip if spread > this (points). 0 = disabled
input ulong  InpMagic                  = 778899;// Magic number (unique EA id)
input ulong  InpDeviation              = 20;    // Max price deviation (points)

//============================ GLOBALS ==============================
CTrade   g_trade;
int      g_emaHandle     = INVALID_HANDLE;
int      g_atrM5Handle   = INVALID_HANDLE;
int      g_atrBiasHandle = INVALID_HANDLE;
datetime g_lastM5Bar = 0;
long     g_tradedKey = 0;   // NY date key (yyyymmdd) of the window we last traded

struct Signal
{
   double entry;
   double sl;
   double tp;
   double gapTop;
   double gapBottom;
};

//+------------------------------------------------------------------+
//| Date / DST helpers                                               |
//+------------------------------------------------------------------+
int WeekdayOf(int year,int mon,int day)
{
   MqlDateTime d; d.year=year; d.mon=mon; d.day=day; d.hour=0; d.min=0; d.sec=0;
   datetime t=StructToTime(d);
   MqlDateTime o; TimeToStruct(t,o);
   return o.day_of_week; // 0 = Sunday
}

datetime DateAt(int year,int mon,int day)
{
   MqlDateTime d; d.year=year; d.mon=mon; d.day=day; d.hour=0; d.min=0; d.sec=0;
   return StructToTime(d);
}

int DaysInMonth(int year,int mon)
{
   int dm[12]={31,28,31,30,31,30,31,31,30,31,30,31};
   int n=dm[mon-1];
   if(mon==2 && ((year%4==0 && year%100!=0) || year%400==0)) n=29;
   return n;
}

datetime NthSunday(int year,int mon,int n)
{
   int wd=WeekdayOf(year,mon,1);
   int firstSun = 1 + ((7-wd)%7);
   return DateAt(year,mon,firstSun+(n-1)*7);
}

datetime LastSunday(int year,int mon)
{
   int dim=DaysInMonth(year,mon);
   int wd=WeekdayOf(year,mon,dim);
   return DateAt(year,mon,dim-wd);
}

// US DST: 2nd Sunday March -> 1st Sunday November
bool IsUSDST(datetime t)
{
   MqlDateTime d; TimeToStruct(t,d);
   return (t>=NthSunday(d.year,3,2) && t<NthSunday(d.year,11,1));
}

// EU DST: last Sunday March -> last Sunday October
bool IsEUDST(datetime t)
{
   MqlDateTime d; TimeToStruct(t,d);
   return (t>=LastSunday(d.year,3) && t<LastSunday(d.year,10));
}

//+------------------------------------------------------------------+
//| Convert broker server time -> New York time                     |
//+------------------------------------------------------------------+
datetime ServerToNY(datetime serverTime)
{
   if(InpManualServerToNYOffset!=0)
      return serverTime + (datetime)InpManualServerToNYOffset*3600;

   // server -> GMT
   int serverOff = InpServerGMTOffset;
   if(InpServerUsesDST && IsEUDST(serverTime)) serverOff += 1;
   datetime gmt = serverTime - (datetime)serverOff*3600;

   // GMT -> NY (EST = -5, EDT = -4)
   int nyOff = IsUSDST(gmt) ? -4 : -5;
   return gmt + (datetime)nyOff*3600;
}

bool InWindow(datetime serverNow)
{
   datetime ny=ServerToNY(serverNow);
   MqlDateTime d; TimeToStruct(ny,d);
   int cur   = d.hour*60 + d.min;
   int start = InpWindowStartHour*60 + InpWindowStartMin;
   int end   = InpWindowEndHour*60 + InpWindowEndMin;
   return (cur>=start && cur<end);
}

long NYDateKey(datetime serverNow)
{
   datetime ny=ServerToNY(serverNow);
   MqlDateTime d; TimeToStruct(ny,d);
   return (long)d.year*10000 + d.mon*100 + d.day;
}

//+------------------------------------------------------------------+
//| Bias: +1 long-only, -1 short-only, 0 none                        |
//+------------------------------------------------------------------+
int GetBias()
{
   int need = InpUseTrendSlope ? (InpSlopeBars+1) : 1;
   double ema[];
   ArraySetAsSeries(ema,true);
   if(CopyBuffer(g_emaHandle,0,1,need,ema)<need) return 0;
   double c[];
   ArraySetAsSeries(c,true);
   if(CopyClose(_Symbol,InpBiasTF,1,1,c)<1) return 0;

   int dir=0;
   if(c[0]>ema[0]) dir=+1;
   else if(c[0]<ema[0]) dir=-1;
   else return 0;

   // Trend-strength: the EMA itself must slope in the trade's direction.
   if(InpUseTrendSlope)
   {
      double slope = ema[0] - ema[InpSlopeBars]; // newest - older (series ordering)
      if(dir>0 && slope<=0) return 0;            // "uptrend" but EMA not rising -> skip
      if(dir<0 && slope>=0) return 0;            // "downtrend" but EMA not falling -> skip
   }

   // Direction filter (lets us silence the losing side during testing).
   if(InpTradeDir==DIR_LONG_ONLY  && dir<0) return 0;
   if(InpTradeDir==DIR_SHORT_ONLY && dir>0) return 0;

   return dir;
}

//+------------------------------------------------------------------+
//| Find a fresh 3-candle Fair Value Gap (on the last closed M5 bar) |
//+------------------------------------------------------------------+
bool FindFVG(int bias, Signal &s)
{
   MqlRates r[];
   ArraySetAsSeries(r,true);
   if(CopyRates(_Symbol,PERIOD_M5,1,3,r)<3) return false;
   // r[0] = candle 3 (most recent closed), r[1] = candle 2, r[2] = candle 1 (oldest)

   double patternLow  = MathMin(r[0].low , MathMin(r[1].low , r[2].low ));
   double patternHigh = MathMax(r[0].high, MathMax(r[1].high, r[2].high));
   double buffer      = InpSLBufferPoints * _Point;

   if(bias>0)
   {
      // Bullish FVG: low of candle 3 is above high of candle 1
      if(r[0].low > r[2].high)
      {
         s.gapBottom = r[2].high;
         s.gapTop    = r[0].low;
         s.entry     = (s.gapTop + s.gapBottom) / 2.0;
         s.sl        = patternLow - buffer;
         double risk = s.entry - s.sl;
         if(risk<=0) return false;
         s.tp = s.entry + risk*InpRiskReward;
         // valid BUY LIMIT must sit below current ask
         if(s.entry >= SymbolInfoDouble(_Symbol,SYMBOL_ASK)) return false;
         return true;
      }
   }
   else if(bias<0)
   {
      // Bearish FVG: high of candle 3 is below low of candle 1
      if(r[0].high < r[2].low)
      {
         s.gapTop    = r[2].low;
         s.gapBottom = r[0].high;
         s.entry     = (s.gapTop + s.gapBottom) / 2.0;
         s.sl        = patternHigh + buffer;
         double risk = s.sl - s.entry;
         if(risk<=0) return false;
         s.tp = s.entry - risk*InpRiskReward;
         // valid SELL LIMIT must sit above current bid
         if(s.entry <= SymbolInfoDouble(_Symbol,SYMBOL_BID)) return false;
         return true;
      }
   }
   return false;
}

//+------------------------------------------------------------------+
//| Liquidity sweep: did the pattern run a recent low/high first?    |
//+------------------------------------------------------------------+
bool SweepConfirmed(int bias)
{
   int need = 3 + InpSweepLookback;
   MqlRates r[];
   ArraySetAsSeries(r,true);
   if(CopyRates(_Symbol,PERIOD_M5,1,need,r)<need) return false;

   double patLow  = MathMin(r[0].low , MathMin(r[1].low , r[2].low ));
   double patHigh = MathMax(r[0].high, MathMax(r[1].high, r[2].high));
   double priorLow=DBL_MAX, priorHigh=-DBL_MAX;
   for(int i=3;i<need;i++)
   {
      priorLow  = MathMin(priorLow ,r[i].low );
      priorHigh = MathMax(priorHigh,r[i].high);
   }
   if(bias>0) return (patLow  < priorLow );  // swept a recent low before moving up
   else       return (patHigh > priorHigh);  // swept a recent high before moving down
}

//+------------------------------------------------------------------+
//| Latest ATR value from a handle (1 = last closed bar)             |
//+------------------------------------------------------------------+
double AtrVal(int handle)
{
   double a[];
   if(CopyBuffer(handle,0,1,1,a)<1) return 0;
   return a[0];
}

//+------------------------------------------------------------------+
//| Grade a setup 0-100 from trend strength + FVG size + sweep depth |
//+------------------------------------------------------------------+
double QualityScore(int bias, Signal &s)
{
   double atrM5   = AtrVal(g_atrM5Handle);
   double atrBias = AtrVal(g_atrBiasHandle);
   if(atrM5<=0 || atrBias<=0) return 0;

   // 1) Trend strength: how far price sits from the EMA, in bias-ATR units.
   double fTrend=0;
   double ema[]; double c[];
   if(CopyBuffer(g_emaHandle,0,1,1,ema)>=1 && CopyClose(_Symbol,InpBiasTF,1,1,c)>=1)
      fTrend = MathMin(1.0, MathAbs(c[0]-ema[0])/atrBias);

   // 2) FVG size: bigger imbalance = stronger, in M5-ATR units.
   double fFvg = MathMin(1.0, MathAbs(s.gapTop-s.gapBottom)/atrM5);

   // 3) Sweep depth: how far the pattern ran past prior liquidity, in M5-ATR units.
   double fSweep=0;
   int need = 3 + InpSweepLookback;
   MqlRates r[]; ArraySetAsSeries(r,true);
   if(CopyRates(_Symbol,PERIOD_M5,1,need,r)>=need)
   {
      double patLow  = MathMin(r[0].low , MathMin(r[1].low , r[2].low ));
      double patHigh = MathMax(r[0].high, MathMax(r[1].high, r[2].high));
      double priorLow=DBL_MAX, priorHigh=-DBL_MAX;
      for(int i=3;i<need;i++){ priorLow=MathMin(priorLow,r[i].low); priorHigh=MathMax(priorHigh,r[i].high); }
      double depth = (bias>0) ? (priorLow - patLow) : (patHigh - priorHigh);
      if(depth>0) fSweep = MathMin(1.0, depth/atrM5);
   }

   return (fTrend + fFvg + fSweep)/3.0 * 100.0;
}

//+------------------------------------------------------------------+
//| Position size from % risk and stop distance                     |
//+------------------------------------------------------------------+
double CalcLots(double slDistancePrice)
{
   double balance   = AccountInfoDouble(ACCOUNT_BALANCE);
   double riskMoney = balance * InpRiskPercent/100.0;
   double tickValue = SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_VALUE);
   double tickSize  = SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   if(tickSize<=0 || tickValue<=0 || slDistancePrice<=0) return 0;

   double lossPerLot = (slDistancePrice / tickSize) * tickValue;
   if(lossPerLot<=0) return 0;

   double lots = riskMoney / lossPerLot;

   double step  = SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
   double minLot= SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   double maxLot= SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX);
   if(step<=0) step=0.01;

   lots = MathFloor(lots/step)*step;

   if(lots < minLot)
      lots = (InpUseMinLotIfTooSmall ? minLot : 0.0);
   if(lots > maxLot) lots = maxLot;
   return lots;
}

//+------------------------------------------------------------------+
//| Do we already have a position or pending order on this symbol?   |
//+------------------------------------------------------------------+
bool HaveExposure()
{
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong t=PositionGetTicket(i);
      if(t==0) continue;
      if(PositionGetInteger(POSITION_MAGIC)==(long)InpMagic &&
         PositionGetString(POSITION_SYMBOL)==_Symbol)
         return true;
   }
   for(int i=OrdersTotal()-1;i>=0;i--)
   {
      ulong t=OrderGetTicket(i);
      if(t==0) continue;
      if(OrderGetInteger(ORDER_MAGIC)==(long)InpMagic &&
         OrderGetString(ORDER_SYMBOL)==_Symbol)
         return true;
   }
   return false;
}

//+------------------------------------------------------------------+
//| Delete our unfilled pending orders (called once window closes)   |
//+------------------------------------------------------------------+
void DeleteMyPendings()
{
   for(int i=OrdersTotal()-1;i>=0;i--)
   {
      ulong tk=OrderGetTicket(i);
      if(tk==0) continue;
      if(OrderGetInteger(ORDER_MAGIC)!=(long)InpMagic) continue;
      if(OrderGetString(ORDER_SYMBOL)!=_Symbol) continue;
      g_trade.OrderDelete(tk);
   }
}

bool PlaceOrder(int bias, Signal &s, double lots)
{
   double entry=NormalizeDouble(s.entry,_Digits);
   double sl   =NormalizeDouble(s.sl   ,_Digits);
   double tp   =NormalizeDouble(s.tp   ,_Digits);
   bool ok;
   if(bias>0) ok=g_trade.BuyLimit (lots,entry,_Symbol,sl,tp,ORDER_TIME_GTC,0,"SilverBullet");
   else       ok=g_trade.SellLimit(lots,entry,_Symbol,sl,tp,ORDER_TIME_GTC,0,"SilverBullet");

   if(!ok)
      PrintFormat("Order FAILED: %d %s",g_trade.ResultRetcode(),g_trade.ResultRetcodeDescription());
   else
      PrintFormat("Placed %s LIMIT @%.*f  SL %.*f  TP %.*f  lots %.2f",
                  (bias>0?"BUY":"SELL"),_Digits,entry,_Digits,sl,_Digits,tp,lots);
   return ok;
}

//+------------------------------------------------------------------+
//| Move stop to breakeven once price has run far enough in profit   |
//+------------------------------------------------------------------+
void ManageBreakeven()
{
   if(!InpUseBreakeven) return;
   double lock = InpBreakevenLockPoints * _Point;
   for(int i=PositionsTotal()-1;i>=0;i--)
   {
      ulong tk=PositionGetTicket(i);
      if(tk==0) continue;
      if(PositionGetInteger(POSITION_MAGIC)!=(long)InpMagic) continue;
      if(PositionGetString(POSITION_SYMBOL)!=_Symbol)        continue;

      long   type = PositionGetInteger(POSITION_TYPE);
      double open = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl   = PositionGetDouble(POSITION_SL);
      double tp   = PositionGetDouble(POSITION_TP);
      if(tp==0 || InpRiskReward<=0) continue;

      if(type==POSITION_TYPE_BUY)
      {
         double risk    = (tp - open)/InpRiskReward;        // recover original stop distance
         if(risk<=0) continue;
         double trigger = open + InpBreakevenTriggerR*risk;
         double newSL   = NormalizeDouble(open + lock,_Digits);
         double bid     = SymbolInfoDouble(_Symbol,SYMBOL_BID);
         if(bid>=trigger && sl<newSL)
            g_trade.PositionModify(tk,newSL,tp);
      }
      else if(type==POSITION_TYPE_SELL)
      {
         double risk    = (open - tp)/InpRiskReward;
         if(risk<=0) continue;
         double trigger = open - InpBreakevenTriggerR*risk;
         double newSL   = NormalizeDouble(open - lock,_Digits);
         double ask     = SymbolInfoDouble(_Symbol,SYMBOL_ASK);
         if(ask<=trigger && (sl==0 || sl>newSL))
            g_trade.PositionModify(tk,newSL,tp);
      }
   }
}

//+------------------------------------------------------------------+
//| Lifecycle                                                        |
//+------------------------------------------------------------------+
int OnInit()
{
   g_emaHandle = iMA(_Symbol,InpBiasTF,InpEmaPeriod,0,MODE_EMA,PRICE_CLOSE);
   if(g_emaHandle==INVALID_HANDLE)
   {
      Print("Failed to create EMA handle");
      return INIT_FAILED;
   }
   g_atrM5Handle   = iATR(_Symbol,PERIOD_M5,InpAtrPeriod);
   g_atrBiasHandle = iATR(_Symbol,InpBiasTF,InpAtrPeriod);
   if(g_atrM5Handle==INVALID_HANDLE || g_atrBiasHandle==INVALID_HANDLE)
   {
      Print("Failed to create ATR handle");
      return INIT_FAILED;
   }
   g_trade.SetExpertMagicNumber(InpMagic);
   g_trade.SetDeviationInPoints(InpDeviation);
   g_trade.SetTypeFillingBySymbol(_Symbol);
   g_lastM5Bar=0;
   g_tradedKey=0;
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(g_emaHandle!=INVALID_HANDLE)     IndicatorRelease(g_emaHandle);
   if(g_atrM5Handle!=INVALID_HANDLE)   IndicatorRelease(g_atrM5Handle);
   if(g_atrBiasHandle!=INVALID_HANDLE) IndicatorRelease(g_atrBiasHandle);
}

void OnTick()
{
   datetime serverNow=TimeCurrent();
   bool inWin=InWindow(serverNow);

   // Window closed: clean up any unfilled pending order from this morning.
   if(!inWin) DeleteMyPendings();

   // Trail open positions to breakeven (runs every tick, regardless of window).
   ManageBreakeven();

   // Evaluate entries only when a new M5 bar opens (i.e. the prior bar closed).
   datetime t0=iTime(_Symbol,PERIOD_M5,0);
   if(t0==g_lastM5Bar) return;
   g_lastM5Bar=t0;

   if(!inWin) return;

   long key=NYDateKey(serverNow);
   if(key==g_tradedKey) return;   // already took our one trade this window
   if(HaveExposure())    return;  // safety: never stack trades

   // Optional spread guard (gold/oil can be wide).
   if(InpMaxSpreadPoints>0)
   {
      double spread=(SymbolInfoDouble(_Symbol,SYMBOL_ASK)-SymbolInfoDouble(_Symbol,SYMBOL_BID))/_Point;
      if(spread>InpMaxSpreadPoints) return;
   }

   int bias=GetBias();
   if(bias==0) return;

   Signal sig;
   if(!FindFVG(bias,sig)) return;

   if(InpUseSweepFilter && !SweepConfirmed(bias)) return;

   // Quality gate: only take setups scoring above the threshold.
   if(InpMinQualityScore>0)
   {
      double score=QualityScore(bias,sig);
      if(score<InpMinQualityScore)
      {
         PrintFormat("Skip: quality %.0f < min %.0f",score,InpMinQualityScore);
         return;
      }
   }

   double lots=CalcLots(MathAbs(sig.entry-sig.sl));
   if(lots<=0)
   {
      Print("Lot size = 0 (risk too small for min lot). Skipping. See InpUseMinLotIfTooSmall.");
      return;
   }

   if(PlaceOrder(bias,sig,lots))
      g_tradedKey=key;
}
//+------------------------------------------------------------------+
