
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Package,
  TrendingDown,
  Clock,
  RefreshCw,
  ShoppingCart,
  IndianRupee,
  CheckCircle,
  BrainCircuit,
  Sparkles,
} from "lucide-react";

import "./recommendations.css";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const typeConfig = {
  out_of_stock: { label: "Out of Stock", icon: AlertTriangle, color: "red" },
  low_stock: { label: "Low Stock", icon: Package, color: "red" },
  stock_running_low: { label: "Running Low", icon: Clock, color: "orange" },
  slow_moving: { label: "Slow Moving", icon: TrendingDown, color: "orange" },
  low_margin: { label: "Low Profit Margin", icon: IndianRupee, color: "purple" },
};

export default function Recommendations() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function fetchRecommendations() {
    try {
      setLoading(true);
      setError("");

      const response = await fetch(`${API}/recommendations/`);

      if (!response.ok) {
        throw new Error("Unable to load recommendations.");
      }

      const result = await response.json();
      setData(result);
    } catch (err) {
      setError(err.message || "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchRecommendations();
  }, []);

  const recommendations = data?.recommendations || [];

  const highPriority = recommendations.filter(
    (item) => item.priority === "high"
  ).length;

  const mediumPriority = recommendations.filter(
    (item) => item.priority === "medium"
  ).length;

  return (
    <div className="recommendations-page">
      <div className="recommendations-header">
        <div>
          <span className="recommendations-eyebrow">
            DUKAANIQ INTELLIGENCE
          </span>
          <h1>Smart Recommendations</h1>
          <p>
            Actionable inventory and business insights based on your
            store's actual sales and stock data.
          </p>
        </div>

        <button
          className="recommendation-refresh"
          onClick={fetchRecommendations}
          disabled={loading}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {loading ? (
        <div className="recommendation-state">
          <RefreshCw className="recommendation-spinner" size={28} />
          <p>Analyzing your store data...</p>
        </div>
      ) : error ? (
        <div className="recommendation-error">
          <AlertTriangle size={22} />
          <div>
            <strong>Unable to load recommendations</strong>
            <p>{error}</p>
            <button onClick={fetchRecommendations}>Try again</button>
          </div>
        </div>
      ) : (
        <>
          <div className="recommendation-stats">
            <div className="recommendation-stat">
              <span>Total Insights</span>
              <strong>{recommendations.length}</strong>
              <small>Generated from last 30 days</small>
            </div>

            <div className="recommendation-stat">
              <span>High Priority</span>
              <strong className="stat-red">{highPriority}</strong>
              <small>Needs immediate attention</small>
            </div>

            <div className="recommendation-stat">
              <span>Medium Priority</span>
              <strong className="stat-orange">{mediumPriority}</strong>
              <small>Review and take action</small>
            </div>
          </div>

          {/* AI-generated business insights */}
          <section className="ai-insights-panel">
            <div className="ai-insights-header">
              <div className="ai-insights-icon">
                <BrainCircuit size={23} />
              </div>
              <div>
                <span className="ai-insights-label">
                 AI-POWERED BUSINESS ANALYSIS
                </span>
               <h2>Business Intelligence</h2>
<p>Actionable insights generated from your store's inventory and sales data.</p>
              </div>
              <Sparkles className="ai-sparkle" size={22} />
            </div>

            {data?.ai_enabled && data?.ai_insights ? (
              <div className="ai-insights-content">
                {data.ai_insights.split("\n").map((line, index) => {
                  const trimmed = line.trim();

                  if (!trimmed) return <div key={index} className="ai-line-space" />;

                  if (trimmed.startsWith("### ")) {
                    return <h4 key={index}>{trimmed.slice(4)}</h4>;
                  }

                  if (trimmed.startsWith("## ")) {
                    return <h3 key={index}>{trimmed.slice(3)}</h3>;
                  }

                  if (trimmed.startsWith("# ")) {
                    return <h3 key={index}>{trimmed.slice(2)}</h3>;
                  }

                  if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
                    return (
                      <div className="ai-insight-bullet" key={index}>
                        <span>â€¢</span>
                        <p>{trimmed.slice(2).replace(/\*\*/g, "").replace(/\*/g, "")}</p>
                      </div>
                    );
                  }

                  if (/^\d+\.\s/.test(trimmed)) {
                    return (
                      <div className="ai-insight-number" key={index}>
                        {trimmed.replace(/\*\*/g, "").replace(/\*/g, "")}
                      </div>
                    );
                  }

                  return (
                    <p key={index}>
                      {trimmed.replace(/\*\*/g, "").replace(/\*/g, "")}
                    </p>
                  );
                })}
              </div>
            ) : (
              <div className="ai-insights-unavailable">
                <AlertTriangle size={18} />
                <p>
                  AI insights are currently unavailable. Your regular
                  inventory recommendations are still working.
                </p>
              </div>
            )}
          </section>

          <div className="recommendation-section-heading">
            <div>
              <h2>Store Insights</h2>
              <p>Recommendations based on your inventory and sales.</p>
            </div>
            <span className="recommendation-count">
              {recommendations.length} insights
            </span>
          </div>

          {recommendations.length === 0 ? (
            <div className="recommendation-empty">
              <CheckCircle size={36} />
              <h3>Everything looks good!</h3>
              <p>
                No issues were identified in the available store data.
              </p>
            </div>
          ) : (
            <div className="recommendation-list">
              {recommendations.map((item, index) => {
                const config = typeConfig[item.type] || typeConfig.low_stock;
                const Icon = config.icon;

                return (
                  <div
                    className="recommendation-card"
                    key={`${item.product_id}-${item.type}-${index}`}
                  >
                    <div className={`recommendation-icon ${config.color}`}>
                      <Icon size={21} />
                    </div>

                    <div className="recommendation-content">
                      <div className="recommendation-card-top">
                        <div>
                          <span className={`recommendation-type ${config.color}`}>
                            {config.label}
                          </span>
                          <h3>{item.product_name}</h3>
                        </div>

                        <span className={`priority-badge ${item.priority}`}>
                          {item.priority} priority
                        </span>
                      </div>

                      <p className="recommendation-message">{item.message}</p>

                      <div className="recommendation-details">
                        {item.current_stock !== undefined && (
                          <span>
                            Current stock: <strong>{item.current_stock}</strong>
                          </span>
                        )}

                        {item.quantity_sold_30_days !== undefined && (
                          <span>
                            Sold in 30 days: <strong>{item.quantity_sold_30_days}</strong>
                          </span>
                        )}

                        {item.days_of_stock !== undefined && (
                          <span>
                            Estimated stock days: <strong>{item.days_of_stock}</strong>
                          </span>
                        )}

                        {item.profit_margin !== undefined && (
                          <span>
                            Margin: <strong>{item.profit_margin}%</strong>
                          </span>
                        )}
                      </div>

                      <div className="recommendation-action">
                        <ShoppingCart size={15} />
                        <span>{item.action}</span>
                      </div>

                      {item.suggested_reorder_quantity !== undefined && (
                        <div className="suggested-quantity">
                          Suggested reorder:{" "}
                          <strong>{item.suggested_reorder_quantity} units</strong>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {data?.generated_at && (
            <p className="recommendation-updated">
              Last generated: {new Date(data.generated_at).toLocaleString("en-IN")}
            </p>
          )}
        </>
      )}
    </div>
  );
}

