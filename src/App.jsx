
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useState, useEffect, useRef } from "react";

import DailyUploadsPage from "./daily_uploads.jsx";
import InventoryManagement from "./inventory_management.jsx";
import Recommendations from "./recommendations.jsx";

import {
  LayoutDashboard,
  Lightbulb,
  MessageSquare,
  Upload,
  Package,
  Settings,
  Search,
  Bell,
  Store,
  ShoppingCart,
  Menu,
  X,
  Send,
  Trash2,
  Sparkles,
} from "lucide-react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";

import "./App.css";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// =====================================================
// DASHBOARD
// =====================================================

function Dashboard() {
  const [dashboardData, setDashboardData] = useState(null);
  const [days, setDays] = useState(7);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadDashboard() {
    try {
      setLoading(true);
      setError("");

      const response = await fetch(
        `${API_URL}/dashboard/overview?days=${days}`
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          result.detail || "Unable to load dashboard data."
        );
      }

      setDashboardData(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, [days]);

  function formatMoney(value, decimals = 0) {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: decimals,
      minimumFractionDigits: decimals,
    }).format(Number(value || 0));
  }

  const summary = dashboardData?.summary || {};
  const inventory = dashboardData?.inventory || {};
  const purchaseSummary = dashboardData?.purchase_summary || {};

  const lowStockProducts = inventory.low_stock_products || [];
  const topProducts = dashboardData?.top_products || [];
  const recentMovements = dashboardData?.recent_movements || [];
  const recentSales = dashboardData?.recent_sales || [];
  const dailySales = dashboardData?.daily_sales || [];

  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>Store Overview</h1>
          <p>
            Your sales performance, inventory and business activity.
          </p>
        </div>

        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "10px",
            flexWrap: "wrap",
          }}
        >
          <button
            className="review-button"
            onClick={() => setDays(7)}
            style={{
              background: days === 7 ? "#168b70" : "#ffffff",
              color: days === 7 ? "#ffffff" : "#333333",
              border: "1px solid #dce5e2",
            }}
          >
            7 Days
          </button>

          <button
            className="review-button"
            onClick={() => setDays(30)}
            style={{
              background: days === 30 ? "#168b70" : "#ffffff",
              color: days === 30 ? "#ffffff" : "#333333",
              border: "1px solid #dce5e2",
            }}
          >
            30 Days
          </button>

          <button
            className="review-button"
            onClick={loadDashboard}
            disabled={loading}
          >
            {loading ? "Loading..." : "Refresh Data"}
          </button>
        </div>
      </div>

      {loading && !dashboardData && (
        <div className="panel">
          Loading your store data...
        </div>
      )}

      {error && (
        <div className="panel">
          <h3>Unable to load dashboard</h3>
          <p style={{ color: "#d16b5e" }}>{error}</p>
          <p>Check that your FastAPI backend is running.</p>

          <button className="review-button" onClick={loadDashboard}>
            Try Again
          </button>
        </div>
      )}

      {dashboardData && (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-top">
                <span>Sales Revenue</span>
                <span className="kpi-icon green">
                  <ShoppingCart size={19} />
                </span>
              </div>
              <h2>{formatMoney(summary.revenue)}</h2>
              <p>Last {days} days</p>
            </div>

            <div className="kpi-card">
              <div className="kpi-top">
                <span>Total Orders</span>
                <span className="kpi-icon blue">
                  <Package size={19} />
                </span>
              </div>
              <h2>{summary.orders || 0}</h2>
              <p>Recorded sales bills</p>
            </div>

            <div className="kpi-card">
              <div className="kpi-top">
                <span>Average Order Value</span>
                <span className="kpi-icon orange">
                  <ShoppingCart size={19} />
                </span>
              </div>
              <h2>{formatMoney(summary.average_order_value)}</h2>
              <p>Average revenue per bill</p>
            </div>

            <div className="kpi-card">
              <div className="kpi-top">
                <span>Gross Profit</span>
                <span className="kpi-icon purple">
                  <Lightbulb size={19} />
                </span>
              </div>
              <h2>
                {summary.profit_available
                  ? formatMoney(summary.gross_profit)
                  : "N/A"}
              </h2>
              <p>
                {summary.profit_available
                  ? "Estimated after discounts"
                  : "Cost data is incomplete"}
              </p>
            </div>
          </div>

          <div className="dashboard-grid">
            <div className="panel sales-panel">
              <div className="panel-heading">
                <div>
                  <h3>Sales Overview</h3>
                  <p>Daily revenue over the last {days} days</p>
                </div>
              </div>

              <div className="chart-container">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={dailySales}
                    margin={{
                      top: 10,
                      right: 15,
                      left: 5,
                      bottom: 5,
                    }}
                  >
                    <CartesianGrid
                      strokeDasharray="3 3"
                      vertical={false}
                      stroke="#edf1f0"
                    />

                    <XAxis
                      dataKey="day"
                      axisLine={false}
                      tickLine={false}
                      tick={{ fontSize: 10 }}
                      interval={days === 7 ? 0 : 4}
                    />

                    <YAxis
                      axisLine={false}
                      tickLine={false}
                      tick={{ fontSize: 10 }}
                      tickFormatter={(value) =>
                        value >= 1000
                          ? `â‚¹${(value / 1000).toFixed(0)}k`
                          : `â‚¹${value}`
                      }
                    />

                    <Tooltip
                      formatter={(value) => [
                        formatMoney(value),
                        "Sales Revenue",
                      ]}
                      labelFormatter={(label) => `Date: ${label}`}
                    />

                    <Bar
                      dataKey="sales"
                      name="Sales"
                      fill="#168b70"
                      radius={[6, 6, 0, 0]}
                      barSize={days === 7 ? 35 : 18}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="panel insight-panel">
              <div className="insight-heading">
                <span className="insight-icon">
                  <Lightbulb size={19} />
                </span>
                <div>
                  <h3>Business Insights</h3>
                  <p>Based on your database records</p>
                </div>
              </div>

              <h4>Sales performance</h4>
              <p>
                Your store recorded {formatMoney(summary.revenue)}
                {" "}in revenue across {summary.orders || 0} bills
                during the selected period.
              </p>

              <h4 style={{ marginTop: "20px" }}>
                Purchase activity
              </h4>
              <p>
                {purchaseSummary.invoice_count || 0} purchase invoices
                worth {formatMoney(purchaseSummary.total_amount)}
                {" "}were recorded during this period.
              </p>

              <h4 style={{ marginTop: "20px" }}>
                Inventory position
              </h4>
              <p>
                You have {inventory.active_products || 0} active
                products and {inventory.total_stock_units || 0}
                {" "}units currently in stock.
              </p>
            </div>
          </div>

          <div className="dashboard-bottom-grid">
            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Products Requiring Attention</h3>
                  <p>
                    {inventory.low_stock_count || 0} low-stock products
                    {" Â· "}
                    {inventory.out_of_stock_count || 0} out of stock
                  </p>
                </div>
              </div>

              <div className="alert-list">
                {lowStockProducts.slice(0, 8).map((product) => (
                  <div className="alert-row" key={product.product_id}>
                    <span
                      className={`alert-dot ${
                        product.status === "Out of Stock"
                          ? "red-dot"
                          : "orange-dot"
                      }`}
                    />

                    <div>
                      <strong>{product.product_name}</strong>
                      <span>{product.status}</span>
                    </div>

                    <span className="alert-count">
                      {product.stock_quantity} units
                    </span>
                  </div>
                ))}

                {lowStockProducts.length === 0 && (
                  <p>No inventory alerts right now.</p>
                )}
              </div>
            </div>

            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Top-Selling Products</h3>
                  <p>Ranked by units sold in the selected period</p>
                </div>
              </div>

              <div className="alert-list">
                {topProducts.map((product, index) => (
                  <div className="alert-row" key={product.product_id}>
                    <span className="alert-count">#{index + 1}</span>
                    <div>
                      <strong>{product.product_name}</strong>
                      <span>{product.units_sold} units sold</span>
                    </div>
                    <span className="alert-count">
                      {formatMoney(product.revenue)}
                    </span>
                  </div>
                ))}

                {topProducts.length === 0 && (
                  <p>No sales item data found for this period.</p>
                )}
              </div>
            </div>
          </div>

          <div className="dashboard-bottom-grid">
            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Recent Sales</h3>
                  <p>Latest recorded bills</p>
                </div>
              </div>

              <div className="alert-list">
                {recentSales.map((sale) => (
                  <div className="alert-row" key={sale.sale_id}>
                    <span className="alert-dot green-dot" />
                    <div>
                      <strong>{sale.bill_number}</strong>
                      <span>
                        {new Date(sale.sale_date).toLocaleString("en-IN", {
                          day: "2-digit",
                          month: "short",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </span>
                    </div>
                    <span className="alert-count">
                      {formatMoney(sale.net_total)}
                    </span>
                  </div>
                ))}

                {recentSales.length === 0 && (
                  <p>No sales recorded in this period.</p>
                )}
              </div>
            </div>

            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Recent Inventory Activity</h3>
                  <p>Latest stock movements</p>
                </div>
              </div>

              <div className="alert-list">
                {recentMovements.map((movement) => (
                  <div className="alert-row" key={movement.movement_id}>
                    <span className="alert-dot orange-dot" />
                    <div>
                      <strong>{movement.product_name}</strong>
                      <span>
                        {movement.movement_type} Â·{" "}
                        {movement.quantity_change > 0 ? "+" : ""}
                        {movement.quantity_change} units
                      </span>
                    </div>
                    <span className="alert-count">
                      {movement.stock_after} left
                    </span>
                  </div>
                ))}

                {recentMovements.length === 0 && (
                  <p>No inventory movements recorded yet.</p>
                )}
              </div>
            </div>
          </div>

          {loading && (
            <p style={{ color: "#777", marginTop: "12px" }}>
              Updating dashboard...
            </p>
          )}
        </>
      )}
    </div>
  );
}

// =====================================================
// ASK DUKAANIQ
// =====================================================
function AskDukaanIQ() {
  const [question, setQuestion] = useState("");

  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! I'm DukaanIQ. Ask me about your inventory, products, sales, revenue, profit or store performance.",
    },
  ]);

  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);

  const suggestions = [
    "How are my sales?",
    "Which products are low on stock?",
    "Show my top-selling products",
    "What is my total revenue?",
    "Which products are out of stock?",
    "How is my inventory performing?",
  ];

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, loading]);

  async function sendMessage(event, suggestedQuestion = null) {
    if (event) event.preventDefault();

    const userQuestion = (
      suggestedQuestion || question
    ).trim();

    if (!userQuestion || loading) return;

    setMessages((previous) => [
      ...previous,
      { role: "user", text: userQuestion },
    ]);

    setQuestion("");
    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/assistant/ask`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question: userQuestion,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Unable to process your question."
        );
      }

      const answer =
        data.answer ||
        data.message ||
        data.response ||
        "I couldn't generate an answer for that question.";

      setMessages((previous) => [
        ...previous,
        { role: "assistant", text: answer },
      ]);
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          text: `Sorry, something went wrong: ${error.message}. Please check whether the backend is running.`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function clearChat() {
    setMessages([
      {
        role: "assistant",
        text: "Hello! I'm DukaanIQ. Ask me about your inventory, products, sales, revenue, profit or store performance.",
      },
    ]);

    setQuestion("");
  }

  return (
    <div className="page-content chat-page">
      <div className="page-heading">
        <div>
          <h1>Ask DukaanIQ</h1>
          <p>
            Ask questions about your store in simple language.
          </p>
        </div>

        <button
          type="button"
          onClick={clearChat}
          disabled={loading}
        >
          <Trash2 size={16} />
          Clear Chat
        </button>
      </div>

      <div className="chat-container">
        <div className="chat-welcome">
          <div className="chat-logo">
            <MessageSquare size={23} />
          </div>

          <h2>Your AI Store Assistant</h2>

          <p>
            Understand your business data with simple questions.
          </p>

          <div className="suggestion-list">
            {suggestions.map((item) => (
              <button
                key={item}
                type="button"
                disabled={loading}
                onClick={() => sendMessage(null, item)}
              >
                {item}
                <span>â†’</span>
              </button>
            ))}
          </div>
        </div>

        <div className="chat-messages">
          {messages.map((message, index) => (
            <div
              className={`chat-message ${message.role}`}
              key={index}
            >
              <div className="chat-message-avatar">
                {message.role === "assistant" ? (
                  <Store size={16} />
                ) : (
                  "You"
                )}
              </div>

              <div className="chat-message-content">
                {message.role === "assistant" ? (
                  <ReactMarkdown
                    remarkPlugins={[remarkGfm]}
                    components={{
                      table: ({ children }) => (
                        <div className="chat-table-wrapper">
                          <table>{children}</table>
                        </div>
                      ),
                    }}
                  >
                    {message.text}
                  </ReactMarkdown>
                ) : (
                  <p>{message.text}</p>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="chat-message assistant">
              <div className="chat-message-avatar">
                <Sparkles size={16} />
              </div>

              <p>
                DukaanIQ is analysing your store data...
              </p>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        <form
          className="chat-input-area"
          onSubmit={sendMessage}
        >
          <input
            value={question}
            onChange={(event) =>
              setQuestion(event.target.value)
            }
            placeholder="Ask anything about your store..."
            disabled={loading}
          />

          <button
            type="submit"
            disabled={loading || !question.trim()}
          >
            <Send size={16} />
            {loading ? "Thinking..." : "Send"}
          </button>
        </form>

        <p className="chat-disclaimer">
          Answers are generated using your store's recorded database information.
        </p>
      </div>
    </div>
  );
}
// =====================================================
// SETTINGS
// =====================================================

function SettingsPage() {
  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <h1>Settings</h1>
          <p>Manage your store preferences.</p>
        </div>
      </div>

      <div className="panel settings-card">
        <h3>Store Information</h3>
        <p>Store name: My Grocery Store</p>
        <p>Business type: Grocery / Kirana</p>
        <p>Account setup and language preferences will be added later.</p>
      </div>
    </div>
  );
}

// =====================================================
// NAVIGATION
// =====================================================

const navigation = [
  { name: "Dashboard", icon: LayoutDashboard },
  { name: "Daily Recommendations", icon: Lightbulb },
  { name: "Ask DukaanIQ", icon: MessageSquare },
  { name: "Daily Uploads", icon: Upload },
  { name: "Products & Inventory", icon: Package },
  { name: "Settings", icon: Settings },
];

// =====================================================
// MAIN APP
// =====================================================

export default function App() {
  const [activePage, setActivePage] = useState("Dashboard");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  function renderPage() {
    switch (activePage) {
      case "Dashboard":
        return <Dashboard />;

      case "Daily Recommendations":
        return <Recommendations />;

      case "Ask DukaanIQ":
        return <AskDukaanIQ />;

      case "Daily Uploads":
        return <DailyUploadsPage />;

      case "Products & Inventory":
        return <InventoryManagement />;

      case "Settings":
        return <SettingsPage />;

      default:
        return <Dashboard />;
    }
  }

  return (
    <div className="app-layout">
      {sidebarOpen && (
        <button
          className="mobile-sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
        />
      )}

      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-icon">
            <Store size={22} />
          </div>

          <div>
            <h2>DukaanIQ</h2>
            <span>SMART RETAIL INTELLIGENCE</span>
          </div>

          <button
            className="mobile-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close menu"
          >
            <X size={20} />
          </button>
        </div>

        <div className="store-selector">
          <div className="store-avatar">
            <Store size={18} />
          </div>
          <div>
            <strong>My Grocery Store</strong>
            <span>Owner account</span>
          </div>
        </div>

        <p className="nav-label">WORKSPACE</p>

        <nav className="sidebar-nav">
          {navigation.map((item) => {
            const Icon = item.icon;

            return (
              <button
                key={item.name}
                className={`nav-item ${
                  activePage === item.name ? "active" : ""
                }`}
                onClick={() => {
                  setActivePage(item.name);
                  setSidebarOpen(false);
                }}
              >
                <Icon size={19} />
                <span>{item.name}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="footer-avatar">AK</div>
          <div>
            <strong>Store Owner</strong>
            <span>Free Plan</span>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="mobile-menu"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu size={21} />
            </button>

            <div className="breadcrumb">
              Workspace <span>/</span>
              <strong>{activePage}</strong>
            </div>
          </div>

          <div className="topbar-right">
            <div className="global-search">
              <Search size={17} />
              <input placeholder="Search..." />
              <kbd>âŒ˜ K</kbd>
            </div>

            <button
              className="notification-button"
              aria-label="Notifications"
            >
              <Bell size={19} />
            </button>

            <div className="topbar-avatar">AK</div>
          </div>
        </header>

        {renderPage()}
      </main>
    </div>
  );
}

