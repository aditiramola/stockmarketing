import React, { useState, useEffect, useRef } from 'react';
import {
  TrendingUp,
  TrendingDown,
  AlertTriangle,
  Activity,
  Target,
  Shield,
  BarChart3,
  ChevronRight,
  DollarSign
} from 'lucide-react';
import socket from '../socket';

const Dashboard = () => {
  const assetMetadata = [
    { symbol: 'AAPL', name: 'Apple Inc.', color: '#007AFF' },
    { symbol: 'MSFT', name: 'Microsoft', color: '#7FBA00' },
    { symbol: 'BTC-USD', name: 'Bitcoin USD', color: '#F7931A' },
    { symbol: 'ETH-USD', name: 'Ethereum USD', color: '#627EEA' },
    { symbol: 'META', name: 'Meta Platforms', color: '#0081FB' },
    { symbol: 'ETC', name: 'Ethereum Classic', color: '#04A5A5' }
  ];

  const [selectedStock, setSelectedStock] = useState('AAPL');
  const [assets, setAssets] = useState(() =>
    assetMetadata.map(meta => ({
      ...meta,
      price: 0,
      volatility: 0,
      history: [],
      signal: 'HOLD',
      confidence: 50,
      stopLoss: 0,
      takeProfit: 0,
      indicators: { rsi: 50, volume: '1.0x', sma: 'Neutral' },
      risk: 'medium'
    }))
  );
  const [newsSentiment, setNewsSentiment] = useState({});
  const canvasRefs = useRef({});
  const currentStock = assets.find(asset => asset.symbol === selectedStock);

  useEffect(() => {
    const symbols = assets.map(a => a.symbol);
    socket.emit('start_stream', { symbols });
    socket.emit('get_news_sentiment', { symbols });

    const handleMarketUpdate = (data) => {
      setAssets(prevAssets => {
        const newAssets = [...prevAssets];
        data.forEach(update => {
          const index = newAssets.findIndex(a => a.symbol === update.symbol);
          if (index !== -1) {
            const oldAsset = newAssets[index];
            const newPrice = update.current_price;
            const newHistory = [...(oldAsset.history || []), newPrice];
            if (newHistory.length > 30) newHistory.shift();
            const tradeSignal = update.trade_signal || {};

            newAssets[index] = {
              ...oldAsset,
              price: newPrice,
              volatility: tradeSignal.volatility ?? oldAsset.volatility,
              history: newHistory,
              signal: tradeSignal.signal ?? oldAsset.signal,
              confidence: tradeSignal.confidence ?? oldAsset.confidence,
              stopLoss: tradeSignal.levels?.stop_loss ?? oldAsset.stopLoss,
              takeProfit: tradeSignal.levels?.take_profit ?? oldAsset.takeProfit,
              indicators: {
                rsi: tradeSignal.indicators?.rsi ?? oldAsset.indicators.rsi,
                volume: tradeSignal.indicators?.volume_ratio
                  ? `${tradeSignal.indicators.volume_ratio}x`
                  : oldAsset.indicators.volume,
                sma: tradeSignal.indicators?.sma ?? oldAsset.indicators.sma
              },
              risk: (tradeSignal.risk_level ?? oldAsset.risk).toLowerCase()
            };
          }
        });
        return newAssets;
      });
    };

    const handleNewsUpdate = (payload) => {
      if (payload && typeof payload === 'object') {
        setNewsSentiment(payload);
      }
    };

    socket.on('market_update', handleMarketUpdate);
    socket.on('news_sentiment_update', handleNewsUpdate);

    return () => {
      socket.off('market_update', handleMarketUpdate);
      socket.off('news_sentiment_update', handleNewsUpdate);
    };
  }, []);

  useEffect(() => {
    assets.forEach(asset => drawChart(asset.symbol));
  }, [assets]);

  const drawChart = (symbol) => {
    const canvas = canvasRefs.current[symbol];
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const asset = assets.find(a => a.symbol === symbol);
    if (!asset || !asset.history || asset.history.length < 2) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const width = canvas.width, height = canvas.height, padding = 10;
    const chartWidth = width - padding * 2, chartHeight = height - padding * 2;
    const history = asset.history;
    const min = Math.min(...history), max = Math.max(...history), range = max - min || 1;

    ctx.beginPath();
    ctx.strokeStyle = asset.color;
    ctx.lineWidth = 2;

    for (let i = 0; i < history.length; i++) {
      const x = padding + (i / (history.length - 1)) * chartWidth;
      const y = padding + chartHeight - ((history[i] - min) / range) * chartHeight;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  };

  const handleStockClick = (symbol) => setSelectedStock(symbol);

  const getSignalColor = (signal) => {
    switch(signal) {
      case 'BUY': return 'bg-green-500/20 text-green-400 border-green-500/30';
      case 'SELL': return 'bg-red-500/20 text-red-400 border-red-500/30';
      case 'HOLD': return 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30';
      default: return 'bg-gray-500/20 text-gray-400 border-gray-500/30';
    }
  };

  const getSignalIcon = (signal) => {
    switch(signal) {
      case 'BUY': return <TrendingUp className="w-6 h-6" />;
      case 'SELL': return <TrendingDown className="w-6 h-6" />;
      case 'HOLD': return <Activity className="w-6 h-6" />;
      default: return <Activity className="w-6 h-6" />;
    }
  };

  const getRiskColor = (risk) => {
    switch(risk) {
      case 'low': return 'bg-green-500/20 text-green-400 border-green-500/30';
      case 'medium': return 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30';
      case 'high': return 'bg-red-500/20 text-red-400 border-red-500/30';
      default: return 'bg-gray-500/20 text-gray-400 border-gray-500/30';
    }
  };

  const formatPrice = (price, symbol) => {
    if (!price) return '$0.00';
    if (symbol.includes('USD') && price > 1000) {
      return `$${price.toLocaleString('en-US', { minimumFractionDigits: 2 })}`;
    }
    return `$${price.toFixed(2)}`;
  };

  const getSentimentBadgeClasses = (label) => {
    switch (label) {
      case 'Positive': return 'bg-green-500/20 text-green-400 border-green-500/30';
      case 'Negative': return 'bg-red-500/20 text-red-400 border-red-500/30';
      default: return 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30';
    }
  };

  const currentSentiment = currentStock ? newsSentiment[currentStock.symbol] : null;
  if (!currentStock) return null;

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-900 to-gray-950 text-white p-4 md:p-6">
      {/* Header */}
      <div className="mb-6 md:mb-8">
        <div className="flex items-center justify-between mb-2">
          <h1 className="text-2xl md:text-3xl font-bold bg-gradient-to-r from-cyan-400 to-blue-500 bg-clip-text text-transparent">
            AI Trading Dashboard
          </h1>
          <div className="flex items-center space-x-2">
            <div className="w-2 h-2 bg-green-400 rounded-full animate-pulse"></div>
            <span className="text-sm text-green-400">LIVE</span>
          </div>
        </div>
        <p className="text-gray-400">Real-time signals with risk analysis</p>
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 md:gap-6">
        {/* Asset Cards */}
        <div className="lg:col-span-2">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 md:gap-6">
            {assets.map((asset) => (
              <div
                key={asset.symbol}
                onClick={() => handleStockClick(asset.symbol)}
                className={`bg-gray-800/50 backdrop-blur-sm border rounded-xl p-4 transition-all duration-300 hover:shadow-xl cursor-pointer transform hover:-translate-y-1 ${
                  selectedStock === asset.symbol
                    ? 'border-blue-500 shadow-lg shadow-blue-900/20'
                    : 'border-gray-700/50 hover:border-gray-600/50'
                }`}
              >
                <div className="flex justify-between items-start mb-3">
                  <div>
                    <h3 className="text-lg font-semibold">{asset.symbol}</h3>
                    <p className="text-sm text-gray-400">{asset.name}</p>
                  </div>
                  <div className="flex items-center">
                    <DollarSign className="w-4 h-4 text-green-400" />
                    {selectedStock === asset.symbol && (
                      <ChevronRight className="w-4 h-4 text-blue-400 ml-1" />
                    )}
                  </div>
                </div>
                <div className="mb-4">
                  <div className="text-2xl font-bold font-mono">
                    {formatPrice(asset.price, asset.symbol)}
                  </div>
                  <div className="text-xs text-gray-400 mt-1">Live price movement</div>
                </div>
                <div className="h-20 w-full">
                  <canvas
                    ref={el => canvasRefs.current[asset.symbol] = el}
                    width={300}
                    height={80}
                    className="w-full h-full"
                  />
                </div>
                {selectedStock !== asset.symbol && (
                  <div className="text-xs text-gray-500 text-center mt-2">
                    Click for trade analysis
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* News Sentiment */}
          <div className="mt-6 bg-gray-800/50 backdrop-blur-sm border border-gray-700/50 rounded-xl p-5">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold flex items-center gap-2">
                <BarChart3 className="w-5 h-5 text-cyan-400" />
                News Sentiment
              </h2>
              <div className={`px-3 py-1 rounded-full text-xs border ${currentSentiment ? getSentimentBadgeClasses(currentSentiment.overall_sentiment) : 'border-gray-700/50 text-gray-400 bg-gray-800/50'}`}>
                {currentSentiment ? currentSentiment.overall_sentiment : 'No Data'}
              </div>
            </div>
            {currentSentiment && currentSentiment.articles && currentSentiment.articles.length > 0 ? (
              <div className="space-y-3">
                {currentSentiment.articles.map((article, index) => (
                  <div key={`${currentStock.symbol}-news-${index}`} className="p-3 rounded-lg bg-gray-900/40 border border-gray-700/50">
                    <div className="flex items-center justify-between mb-1">
                      <div className="text-xs text-gray-400 truncate max-w-[70%]">{article.publisher || 'News'}</div>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] border ${getSentimentBadgeClasses(article.sentiment)}`}>
                        {article.sentiment}
                      </span>
                    </div>
                    <div className="text-sm font-medium text-white line-clamp-2 mb-1">{article.title}</div>
                    <div className="flex items-center justify-between text-[11px] text-gray-500">
                      <span>{new Date(article.published_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}</span>
                      {article.url && <a href={article.url} target="_blank" rel="noreferrer" className="text-cyan-400 hover:text-cyan-300 underline">View</a>}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-sm text-gray-400">No recent news sentiment available for {currentStock.symbol}.</div>
            )}
          </div>
        </div>

        {/* Right Sidebar */}
        <div className="space-y-6">
          <div className="bg-gray-800/50 backdrop-blur-sm border border-gray-700/50 rounded-xl p-5">
            <div className="mb-6">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-3">
                  <div className="w-12 h-12 rounded-xl flex items-center justify-center font-bold text-lg" style={{ background: `linear-gradient(135deg, ${currentStock.color}20, ${currentStock.color}10)`, border: `2px solid ${currentStock.color}40` }}>
                    {currentStock.symbol}
                  </div>
                  <div>
                    <h2 className="text-xl font-bold">{currentStock.name}</h2>
                    <p className="text-gray-400">Trade Signal Analysis</p>
                  </div>
                </div>
              </div>
              <div className="text-center text-3xl font-bold font-mono mb-1">{formatPrice(currentStock.price, currentStock.symbol)}</div>
              <div className="text-center text-sm text-gray-400">Current Market Price</div>
            </div>
            <div className={`text-center py-6 mb-6 rounded-xl border-2 ${
              currentStock.signal === 'BUY' ? 'bg-green-500/10 border-green-500/40' :
              currentStock.signal === 'SELL' ? 'bg-red-500/10 border-red-500/40' :
              'bg-yellow-500/10 border-yellow-500/40'
            }`}>
              <div className="flex flex-col items-center justify-center gap-3">
                {getSignalIcon(currentStock.signal)}
                <div className={`text-4xl font-bold ${
                  currentStock.signal === 'BUY' ? 'text-green-400' :
                  currentStock.signal === 'SELL' ? 'text-red-400' :
                  'text-yellow-400'
                }`}>{currentStock.signal}</div>
                <div className="text-sm text-gray-300">Recommended Action</div>
                <div className="text-xs text-gray-400 mt-2">AI-generated trading signal</div>
              </div>
            </div>
            <div className="mb-6">
              <div className="flex justify-between items-center text-sm text-gray-400 mb-2">
                <span>AI Confidence Level</span>
                <span className="font-semibold">{currentStock.confidence}%</span>
              </div>
              <div className="h-3 bg-gray-700/50 rounded-full overflow-hidden">
                <div className="h-full bg-gradient-to-r from-cyan-500 to-blue-500 rounded-full transition-all duration-500" style={{ width: `${currentStock.confidence}%` }} />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4 mb-6">
              <div className="bg-gray-900/50 p-4 rounded-lg border border-gray-700/50">
                <div className="flex items-center gap-2 text-gray-400 mb-2"><Shield className="w-4 h-4" /><span className="text-sm">Stop Loss</span></div>
                <div className="font-semibold font-mono text-lg">{formatPrice(currentStock.stopLoss, currentStock.symbol)}</div>
                <div className="text-xs text-red-400 mt-1">{currentStock.price ? ((currentStock.price - currentStock.stopLoss) / currentStock.price * 100).toFixed(1) : '0'}% downside protection</div>
              </div>
              <div className="bg-gray-900/50 p-4 rounded-lg border border-gray-700/50">
                <div className="flex items-center gap-2 text-gray-400 mb-2"><Target className="w-4 h-4" /><span className="text-sm">Take Profit</span></div>
                <div className="font-semibold font-mono text-lg">{formatPrice(currentStock.takeProfit, currentStock.symbol)}</div>
                <div className="text-xs text-green-400 mt-1">{currentStock.price ? ((currentStock.takeProfit - currentStock.price) / currentStock.price * 100).toFixed(1) : '0'}% potential gain</div>
              </div>
            </div>
            <div>
              <h3 className="text-sm text-gray-400 mb-3 flex items-center gap-2"><BarChart3 className="w-4 h-4" />Technical Indicators</h3>
              <div className="grid grid-cols-3 gap-3">
                <div className="text-center p-3 bg-gray-900/30 rounded-lg border border-gray-700/30">
                  <div className="text-xs text-gray-400 mb-1">RSI</div>
                  <div className={`font-semibold text-lg ${currentStock.indicators.rsi > 70 ? 'text-red-400' : currentStock.indicators.rsi < 30 ? 'text-green-400' : 'text-white'}`}>{currentStock.indicators.rsi}</div>
                </div>
                <div className="text-center p-3 bg-gray-900/30 rounded-lg border border-gray-700/30">
                  <div className="text-xs text-gray-400 mb-1">Volume</div>
                  <div className="font-semibold text-lg">{currentStock.indicators.volume}</div>
                </div>
                <div className="text-center p-3 bg-gray-900/30 rounded-lg border border-gray-700/30">
                  <div className="text-xs text-gray-400 mb-1">SMA 20/50</div>
                  <div className={`font-semibold text-lg ${currentStock.indicators.sma === 'Bullish' ? 'text-green-400' : currentStock.indicators.sma === 'Bearish' ? 'text-red-400' : 'text-yellow-400'}`}>{currentStock.indicators.sma}</div>
                </div>
              </div>
            </div>
          </div>

          {/* Risk Overview */}
          <div className="bg-gray-800/50 backdrop-blur-sm border border-gray-700/50 rounded-xl p-5">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold flex items-center gap-2"><AlertTriangle className="w-5 h-5 text-yellow-400" />Risk Overview</h2>
              <div className={`px-3 py-1 rounded-full text-xs border ${getRiskColor(currentStock.risk)}`}>{currentStock.risk.toUpperCase()} RISK</div>
            </div>
            <div className="space-y-3">
              {assets.map((asset) => (
                <div key={asset.symbol} onClick={() => handleStockClick(asset.symbol)} className={`flex items-center justify-between p-3 rounded-lg border cursor-pointer transition-all duration-200 ${selectedStock === asset.symbol ? 'bg-gray-700/50 border-gray-600' : 'border-gray-700/50 hover:bg-gray-700/30'}`}>
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg flex items-center justify-center font-semibold text-sm" style={{ background: `linear-gradient(135deg, ${asset.color}20, ${asset.color}10)`, border: `1px solid ${asset.color}30` }}>{asset.symbol.charAt(0)}</div>
                    <div><div className="font-medium">{asset.symbol}</div><div className="text-xs text-gray-400">{asset.name}</div></div>
                  </div>
                  <div className="text-right">
                    <div className="font-semibold font-mono">{formatPrice(asset.price, asset.symbol)}</div>
                    <div className="text-xs text-gray-400">Click to analyze</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Status Bar */}
      <div className="mt-6 pt-4 border-t border-gray-800/50">
        <div className="flex items-center justify-between text-sm text-gray-400">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2"><div className="w-2 h-2 bg-green-400 rounded-full animate-pulse"></div><span>Connected to live feed</span></div>
            <span>•</span>
            <span>Analyzing: <span className="font-semibold text-white">{currentStock.symbol}</span> - Signal: <span className={`font-semibold ${currentStock.signal === 'BUY' ? 'text-green-400' : currentStock.signal === 'SELL' ? 'text-red-400' : 'text-yellow-400'}`}>{currentStock.signal}</span></span>
            <span>•</span>
            <span>Last update: {new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}</span>
          </div>
          <div className="text-xs">Click any asset to view AI trading signals</div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;