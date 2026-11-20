import unittest
import pandas as pd
from financial_simulator import Settings, clean_data, signals, backtest, backtest_steps, metrics

class SimulatorTests(unittest.TestCase):
    def setUp(self):
        self.dates = pd.bdate_range('2024-01-01', periods=6)
        self.bars = pd.DataFrame({'Open':[10,10,12,11,14,15], 'Close':[10,12,11,14,15,16], 'Volume':100}, index=self.dates)
    def test_next_open_costs_and_accounting(self):
        orders = pd.Series(['BUY','HOLD','SELL','HOLD','HOLD','HOLD'], index=self.dates)
        history, fills = backtest(self.bars, orders, Settings(100,1,0,1))
        self.assertEqual(fills[0]['Fill date'], self.dates[1].date())
        self.assertEqual(fills[0]['Shares'],9)
        self.assertEqual(fills[1]['Realized P/L'],7)
        self.assertEqual(history.iloc[-1].Cash,107)
        self.assertTrue((history.Cash >= 0).all())
        pd.testing.assert_series_equal(history.Equity, (history.Cash+history.Shares*self.bars.Close).rename('Equity'))
    def test_cap_repeatability_and_incremental(self):
        orders=signals(self.bars.Close,'Buy and hold')
        a,f=backtest(self.bars,orders,Settings(100,1,.001,.5))
        b,g=backtest(self.bars,orders,Settings(100,1,.001,.5))
        pd.testing.assert_frame_equal(a,b)
        self.assertEqual(f,g)
        self.assertLessEqual(f[0]['Shares']*f[0]['Fill price']+1,50)
        iterator=backtest_steps(self.bars,orders,Settings(100,1,0,1))
        self.assertEqual(next(iterator)[0],1)
        self.assertEqual(next(iterator)[0],2)
        iterator.close()
    def test_signals_and_future_isolation(self):
        close=pd.Series([5,4,3,2,3,5,6,4,2,1,4,7],index=pd.bdate_range('2024-01-01',periods=12))
        ma=signals(close,'Moving-average crossover',2,3)
        self.assertEqual(ma.iloc[5],'BUY')
        self.assertEqual(ma.iloc[8],'SELL')
        for strategy in ['Moving-average crossover','RSI mean reversion']:
            altered=close.copy();altered.iloc[9:]=1000
            pd.testing.assert_series_equal(signals(close,strategy,2,3,3).iloc[:9],signals(altered,strategy,2,3,3).iloc[:9])
        self.assertTrue((signals(close,'RSI mean reversion',period=3).iloc[:3]=='HOLD').all())
    def test_validation(self):
        raw=self.bars.reset_index(names='Date')
        valid=clean_data(pd.concat([raw,raw.iloc[:1]]),'2024-01-01','2024-02-01')
        self.assertEqual(len(valid),6)
        for col,value in [('Date','bad'),('Open',0),('Close',float('nan')),('Volume',-1)]:
            bad=raw.copy();bad[col]=bad[col].astype(object);bad.loc[0,col]=value
            with self.assertRaises(ValueError): clean_data(bad,'2024-01-01','2024-02-01')
        with self.assertRaises(ValueError):clean_data(raw,'2025-01-01','2025-01-10')
    def test_no_trades_metrics(self):
        h,f=backtest(self.bars,pd.Series('HOLD',index=self.dates),Settings(100,0,0,1))
        m=metrics(h.Equity,f,100)
        self.assertEqual(m['Total return'],'0.00%')
        self.assertEqual(m['Win rate'],'—')
        self.assertEqual(m['Sharpe ratio'],'—')

if __name__=='__main__':unittest.main()
