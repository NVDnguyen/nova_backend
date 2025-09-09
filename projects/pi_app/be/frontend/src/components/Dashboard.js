// src/components/Dashboard.js
import React, { useState } from 'react';
import { Container, Row, Col, Card, Button, Alert, Navbar, Nav, Dropdown, Modal } from 'react-bootstrap';
import { useAuth } from '../contexts/AuthContext';
import ProductManagement from './ProductManagement';
import HeatmapAnalytics from './HeatmapAnalytics';
import BehaviorAnalytics from './BehaviorAnalytics';

const Dashboard = () => {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState('overview');
  const [showAdminModal, setShowAdminModal] = useState(false);  const handleLogout = () => {
    logout();
  };

  const renderTabContent = () => {
    switch (activeTab) {
      case 'products':
        return <ProductManagement />;
      case 'heatmap':
        return <HeatmapAnalytics />;
      case 'behavior':
        return <BehaviorAnalytics />;
      case 'overview':
      default:
        return renderOverview();
    }
  };

  const renderOverview = () => (
    <>
      <div className="d-flex justify-content-between align-items-center mb-4">
        <h1>Welcome to NOVA-SCI Admin Dashboard</h1>
        <div className="text-muted">
          <i className="fas fa-clock me-1"></i>
          {new Date().toLocaleString()}
        </div>
      </div>
      
      {/* Success Alert */}
      <Alert variant="success" className="mb-4">
        <i className="fas fa-check-circle me-2"></i>
        <strong>Login Successful!</strong> You are now logged in as an administrator.
      </Alert>

      {/* Feature Cards */}
      <Row>
        <Col md={4} className="mb-3">
          <Card className="h-100 border-primary">
            <Card.Body className="text-center">
              <i className="fas fa-box fs-1 text-primary mb-3"></i>
              <Card.Title>Product Management</Card.Title>
              <Card.Text>
                Manage your product inventory, add new items, and update pricing.
              </Card.Text>
              <Button 
                variant="primary" 
                onClick={() => setActiveTab('products')}
              >
                <i className="fas fa-arrow-right me-2"></i>
                Open Products
              </Button>
            </Card.Body>
          </Card>
        </Col>

        <Col md={4} className="mb-3">
          <Card className="h-100 border-info">
            <Card.Body className="text-center">
              <i className="fas fa-map-marked-alt fs-1 text-primary mb-3" style={{fontSize: '3em'}}></i>
              <Card.Title style={{fontSize: '1.3em'}}>Heatmap Analytics</Card.Title>
              <Card.Text>
                Visualize UWB tracking data and movement patterns on the map.
              </Card.Text>
              <Button 
                variant="primary" 
                onClick={() => setActiveTab('heatmap')}
              >
                <i className="fas fa-arrow-right me-2"></i>
                Open Heatmap
              </Button>
            </Card.Body>
          </Card>
        </Col>

        <Col md={4} className="mb-3">
          <Card className="h-100 border-info">
            <Card.Body className="text-center">
              <i className="fas fa-chart-line fs-1 text-primary mb-3" style={{fontSize: '3em'}}></i>
              <Card.Title style={{fontSize: '1.3em'}}>Behavior Analytics</Card.Title>
              <Card.Text>
                Analyze add/remove behavior patterns by hour of day.
              </Card.Text>
              <Button 
                variant="primary" 
                onClick={() => setActiveTab('behavior')}
              >
                <i className="fas fa-arrow-right me-2"></i>
                Open Analytics
              </Button>
            </Card.Body>
          </Card>
        </Col>
      </Row>

      {/* Additional Feature Cards Row */}
      <Row>
        <Col md={4} className="mb-3">
          <Card className="h-100 border-warning">
            <Card.Body className="text-center">
              <i className="fas fa-cog fs-1 text-warning mb-3"></i>
              <Card.Title>System Settings</Card.Title>
              <Card.Text>
                Configure system parameters, integrations, and preferences.
              </Card.Text>
              <Button variant="warning" disabled>Coming Soon</Button>
            </Card.Body>
          </Card>
        </Col>

        <Col md={4} className="mb-3">
          <Card className="h-100 border-dark">
            <Card.Body className="text-center">
              <i className="fas fa-database fs-1 text-dark mb-3"></i>
              <Card.Title>Data Management</Card.Title>
              <Card.Text>
                Import, export, and backup your system data.
              </Card.Text>
              <Button variant="dark" disabled>Coming Soon</Button>
            </Card.Body>
          </Card>
        </Col>

        <Col md={4} className="mb-3">
          <Card className="h-100 border-secondary">
            <Card.Body className="text-center">
              <i className="fas fa-bell fs-1 text-secondary mb-3"></i>
              <Card.Title>Notifications</Card.Title>
              <Card.Text>
                Manage alerts, notifications, and system messages.
              </Card.Text>
              <Button variant="secondary" disabled>Coming Soon</Button>
            </Card.Body>
          </Card>
        </Col>
      </Row>
    </>
  );

  return (
    <div className="min-vh-100" style={{ backgroundColor: '#f8f9fa' }}>
      {/* Top Navigation */}
      <nav className="navbar navbar-expand-lg navbar-dark bg-primary shadow-sm">
        <Container fluid>
          <span className="navbar-brand mb-0 h1">
            <i className="fas fa-tachometer-alt me-2"></i>
            NOVA-SCI Admin Dashboard
          </span>
          
          <div className="navbar-nav ms-auto d-flex flex-row align-items-center">
            {/* Admin Info Dropdown */}
            <div className="nav-item dropdown me-3">
              <button 
                className="btn btn-outline-light dropdown-toggle d-flex align-items-center" 
                type="button" 
                id="adminDropdown" 
                data-bs-toggle="dropdown" 
                aria-expanded="false"
              >
                <i className="fas fa-user-circle me-2"></i>
                Admin
              </button>
              <ul className="dropdown-menu dropdown-menu-end" aria-labelledby="adminDropdown">
                <li>
                  <button 
                    className="dropdown-item" 
                    onClick={() => setShowAdminModal(true)}
                  >
                    <i className="fas fa-info-circle me-2"></i>
                    View Details
                  </button>
                </li>
              </ul>
            </div>
            
            {/* Logout Button */}
            <div className="nav-item">
              <Button variant="outline-light" onClick={handleLogout}>
                <i className="fas fa-sign-out-alt me-2"></i>
                Logout
              </Button>
            </div>
          </div>
        </Container>
      </nav>

      {/* Main Content */}
      <Container fluid className="py-4">
        {/* Navigation Tabs */}
        <Row className="mb-4">
          <Col>
            <ul className="nav nav-tabs">
              <li className="nav-item">
                <button 
                  className={`nav-link ${activeTab === 'overview' ? 'active' : ''}`}
                  onClick={() => setActiveTab('overview')}
                >
                  <i className="fas fa-tachometer-alt me-2"></i>
                  Overview
                </button>
              </li>
              <li className="nav-item">
                <button 
                  className={`nav-link ${activeTab === 'products' ? 'active' : ''}`}
                  onClick={() => setActiveTab('products')}
                >
                  <i className="fas fa-box me-2"></i>
                  Product Management
                </button>
              </li>
              <li className="nav-item">
                <button 
                  className={`nav-link ${activeTab === 'heatmap' ? 'active' : ''}`}
                  onClick={() => setActiveTab('heatmap')}
                  style={{fontSize: '1.1em'}}
                >
                  <i className="fas fa-map-marked-alt me-2 text-primary" style={{fontSize: '1.3em'}}></i>
                  Heatmap Analytics
                </button>
              </li>
              <li className="nav-item">
                <button 
                  className={`nav-link ${activeTab === 'behavior' ? 'active' : ''}`}
                  onClick={() => setActiveTab('behavior')}
                  style={{fontSize: '1.1em'}}
                >
                  <i className="fas fa-chart-line me-2 text-primary" style={{fontSize: '1.3em'}}></i>
                  Behavior Analytics
                </button>
              </li>
            </ul>
          </Col>
        </Row>

        {/* Tab Content */}
        <Row>
          <Col>
            {renderTabContent()}
          </Col>
        </Row>
      </Container>

      {/* Admin Details Modal */}
      <Modal show={showAdminModal} onHide={() => setShowAdminModal(false)} centered>
        <Modal.Header closeButton className="bg-primary text-white">
          <Modal.Title>
            <i className="fas fa-user-shield me-2"></i>
            Administrator Details
          </Modal.Title>
        </Modal.Header>
        <Modal.Body>
          <Row>
            <Col md={6}>
              <div className="mb-3">
                <strong className="text-muted">Email Address</strong>
                <div className="fs-6">{user?.email || 'Unknown'}</div>
              </div>
              <div className="mb-3">
                <strong className="text-muted">User Role</strong>
                <div>
                  <span className="badge bg-success fs-6 px-3 py-2">
                    <i className="fas fa-crown me-1"></i>
                    {user?.role || 'Unknown'}
                  </span>
                </div>
              </div>
            </Col>
            <Col md={6}>
              <div className="mb-3">
                <strong className="text-muted">Session ID</strong>
                <div className="font-monospace text-break" style={{fontSize: '0.9em'}}>
                  {user?.sessionId || 'N/A'}
                </div>
              </div>
              <div className="mb-3">
                <strong className="text-muted">Login Time</strong>
                <div className="fs-6">
                  <i className="fas fa-clock me-1"></i>
                  {new Date().toLocaleString()}
                </div>
              </div>
            </Col>
          </Row>
          
          <hr />
          
          <div className="text-center">
            <div className="mb-2">
              <strong className="text-muted">System Status</strong>
            </div>
            <div className="d-flex justify-content-center gap-3">
              <span className="badge bg-success px-3 py-2">
                <i className="fas fa-check-circle me-1"></i>
                Online
              </span>
              <span className="badge bg-info px-3 py-2">
                <i className="fas fa-shield-alt me-1"></i>
                Authenticated
              </span>
              <span className="badge bg-warning text-dark px-3 py-2">
                <i className="fas fa-key me-1"></i>
                Admin Access
              </span>
            </div>
          </div>
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={() => setShowAdminModal(false)}>
            <i className="fas fa-times me-2"></i>
            Close
          </Button>
        </Modal.Footer>
      </Modal>
    </div>
  );
};

export default Dashboard;
