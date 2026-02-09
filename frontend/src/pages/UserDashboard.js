import React, { useState, useEffect } from 'react';
import { useNavigate, Link, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { vehiclesAPI, buildingsAPI, reservationsAPI } from '../services/api';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Badge } from '../components/ui/badge';
import { toast } from 'sonner';
import { 
  Car, Calendar, MapPin, Plus, LogOut, User, 
  Home, Clock, Building2, ChevronRight, X
} from 'lucide-react';
import { format } from 'date-fns';

const UserDashboard = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [vehicles, setVehicles] = useState([]);
  const [reservations, setReservations] = useState([]);
  const [buildings, setBuildings] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [vehiclesRes, reservationsRes, buildingsRes] = await Promise.all([
        vehiclesAPI.getAll(),
        reservationsAPI.getAll({}),
        buildingsAPI.getAll()
      ]);
      setVehicles(vehiclesRes.data);
      setReservations(reservationsRes.data);
      setBuildings(buildingsRes.data);
    } catch (error) {
      toast.error('Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  const handleCancelReservation = async (reservationId) => {
    try {
      await reservationsAPI.cancel(reservationId);
      toast.success('Reservation cancelled');
      fetchData();
    } catch (error) {
      toast.error('Failed to cancel reservation');
    }
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const activeReservations = reservations.filter(r => 
    r.status === 'pending' || r.status === 'confirmed'
  );
  const pastReservations = reservations.filter(r => 
    r.status === 'completed' || r.status === 'cancelled'
  );

  const getStatusColor = (status) => {
    switch (status) {
      case 'confirmed': return 'bg-green-100 text-green-800';
      case 'pending': return 'bg-yellow-100 text-yellow-800';
      case 'cancelled': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-[#006633]"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 pb-20 md:pb-8" data-testid="user-dashboard">
      {/* Header */}
      <header className="bg-[#006633] text-white px-4 py-4 md:px-8">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-[#FFD700] rounded-lg flex items-center justify-center">
              <Car className="w-6 h-6 text-[#006633]" />
            </div>
            <div>
              <h1 className="font-bold text-lg">CL Parking</h1>
              <p className="text-xs text-white/70">Welcome, {user?.first_name}</p>
            </div>
          </div>
          <Button 
            variant="ghost" 
            className="text-white hover:bg-white/20"
            onClick={handleLogout}
            data-testid="logout-btn"
          >
            <LogOut className="w-5 h-5" />
          </Button>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-6xl mx-auto px-4 py-6 md:px-8 space-y-6">
        {/* Quick Stats */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <Card className="bg-gradient-to-br from-[#006633] to-[#004d26] text-white">
            <CardContent className="p-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-white/70 text-sm">Active Bookings</p>
                  <p className="text-3xl font-bold">{activeReservations.length}</p>
                </div>
                <Calendar className="w-8 h-8 text-[#FFD700]" />
              </div>
            </CardContent>
          </Card>
          
          <Card className="bg-white">
            <CardContent className="p-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-gray-500 text-sm">My Vehicles</p>
                  <p className="text-3xl font-bold text-[#006633]">{vehicles.length}</p>
                </div>
                <Car className="w-8 h-8 text-[#006633]" />
              </div>
            </CardContent>
          </Card>
          
          <Card className="bg-white">
            <CardContent className="p-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-gray-500 text-sm">Buildings</p>
                  <p className="text-3xl font-bold text-[#006633]">{buildings.length}</p>
                </div>
                <Building2 className="w-8 h-8 text-[#006633]" />
              </div>
            </CardContent>
          </Card>
          
          <Card className="bg-[#FFD700]">
            <CardContent className="p-4">
              <Link to="/book" className="block" data-testid="quick-book-link">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-[#006633]/70 text-sm">Quick Book</p>
                    <p className="text-lg font-bold text-[#006633]">Reserve Now</p>
                  </div>
                  <Plus className="w-8 h-8 text-[#006633]" />
                </div>
              </Link>
            </CardContent>
          </Card>
        </div>

        {/* Active Reservations */}
        <section>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-bold text-gray-800">Active Reservations</h2>
            <Link to="/reservations" className="text-[#006633] text-sm font-medium flex items-center gap-1">
              View All <ChevronRight className="w-4 h-4" />
            </Link>
          </div>
          
          {activeReservations.length === 0 ? (
            <Card className="border-dashed border-2 border-gray-200">
              <CardContent className="p-8 text-center">
                <Calendar className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                <p className="text-gray-500">No active reservations</p>
                <Button 
                  className="mt-4 bg-[#006633] hover:bg-[#004d26] rounded-full"
                  onClick={() => navigate('/book')}
                  data-testid="book-now-btn"
                >
                  Book a Spot
                </Button>
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {activeReservations.slice(0, 4).map((reservation) => (
                <Card key={reservation.id} className="overflow-hidden" data-testid={`reservation-card-${reservation.id}`}>
                  <CardContent className="p-4">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-2">
                          <Badge className={getStatusColor(reservation.status)}>
                            {reservation.status}
                          </Badge>
                          <span className="text-xs text-gray-500">{reservation.booking_type}</span>
                        </div>
                        <h3 className="font-semibold text-gray-800">{reservation.building_name}</h3>
                        <p className="text-sm text-gray-500">
                          {reservation.floor_label} • Slot {reservation.slot_label}
                        </p>
                        <div className="flex items-center gap-4 mt-2 text-sm text-gray-600">
                          <span className="flex items-center gap-1">
                            <Calendar className="w-4 h-4" />
                            {format(new Date(reservation.date), 'MMM dd, yyyy')}
                          </span>
                          <span className="flex items-center gap-1">
                            <Clock className="w-4 h-4" />
                            {reservation.start_time} - {reservation.end_time}
                          </span>
                        </div>
                        <p className="mt-2 text-sm font-mono text-[#006633]">
                          {reservation.vehicle_plate}
                        </p>
                      </div>
                      {reservation.status === 'pending' && (
                        <Button
                          variant="ghost"
                          size="sm"
                          className="text-red-500 hover:text-red-700 hover:bg-red-50"
                          onClick={() => handleCancelReservation(reservation.id)}
                          data-testid={`cancel-reservation-${reservation.id}`}
                        >
                          <X className="w-4 h-4" />
                        </Button>
                      )}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </section>

        {/* My Vehicles */}
        <section>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-bold text-gray-800">My Vehicles</h2>
            <Link to="/vehicles" className="text-[#006633] text-sm font-medium flex items-center gap-1">
              Manage <ChevronRight className="w-4 h-4" />
            </Link>
          </div>
          
          {vehicles.length === 0 ? (
            <Card className="border-dashed border-2 border-gray-200">
              <CardContent className="p-8 text-center">
                <Car className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                <p className="text-gray-500">No vehicles registered</p>
                <Button 
                  className="mt-4 bg-[#006633] hover:bg-[#004d26] rounded-full"
                  onClick={() => navigate('/vehicles')}
                >
                  Add Vehicle
                </Button>
              </CardContent>
            </Card>
          ) : (
            <div className="grid gap-4 md:grid-cols-3">
              {vehicles.slice(0, 3).map((vehicle) => (
                <Card key={vehicle.id} className="bg-white" data-testid={`vehicle-card-${vehicle.id}`}>
                  <CardContent className="p-4">
                    <div className="flex items-center gap-3">
                      <div className="w-12 h-12 bg-[#006633]/10 rounded-lg flex items-center justify-center">
                        <Car className="w-6 h-6 text-[#006633]" />
                      </div>
                      <div>
                        <p className="font-mono font-bold text-lg text-[#006633]">{vehicle.plate_number}</p>
                        <p className="text-sm text-gray-500">
                          {[vehicle.color, vehicle.make, vehicle.model].filter(Boolean).join(' ') || 'Vehicle'}
                        </p>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </section>

        {/* Available Buildings */}
        <section>
          <h2 className="text-xl font-bold text-gray-800 mb-4">Available Buildings</h2>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {buildings.map((building) => (
              <Card key={building.id} className="hover:shadow-lg transition-shadow cursor-pointer" 
                onClick={() => navigate(`/book?building=${building.id}`)}
                data-testid={`building-card-${building.id}`}
              >
                <CardContent className="p-4">
                  <div className="flex items-start gap-3">
                    <div className="w-12 h-12 bg-[#FFD700] rounded-lg flex items-center justify-center shrink-0">
                      <Building2 className="w-6 h-6 text-[#006633]" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <h3 className="font-semibold text-gray-800 truncate">{building.name}</h3>
                      <p className="text-sm text-gray-500 flex items-center gap-1 mt-1">
                        <MapPin className="w-4 h-4 shrink-0" />
                        <span className="truncate">{building.address}</span>
                      </p>
                      <div className="flex items-center gap-4 mt-2 text-xs text-gray-500">
                        <span>{building.total_floors} floors</span>
                        <span>{building.floors?.reduce((acc, f) => acc + f.slots.length, 0) || 0} slots</span>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      </main>

      {/* Mobile Bottom Navigation */}
      <nav className="mobile-nav">
        <Link to="/dashboard" className={`mobile-nav-item ${location.pathname === '/dashboard' ? 'active' : ''}`}>
          <Home className="w-5 h-5" />
          <span className="text-xs">Home</span>
        </Link>
        <Link to="/book" className={`mobile-nav-item ${location.pathname === '/book' ? 'active' : ''}`}>
          <Plus className="w-5 h-5" />
          <span className="text-xs">Book</span>
        </Link>
        <Link to="/reservations" className={`mobile-nav-item ${location.pathname === '/reservations' ? 'active' : ''}`}>
          <Calendar className="w-5 h-5" />
          <span className="text-xs">Bookings</span>
        </Link>
        <Link to="/vehicles" className={`mobile-nav-item ${location.pathname === '/vehicles' ? 'active' : ''}`}>
          <Car className="w-5 h-5" />
          <span className="text-xs">Vehicles</span>
        </Link>
        <Link to="/profile" className={`mobile-nav-item ${location.pathname === '/profile' ? 'active' : ''}`}>
          <User className="w-5 h-5" />
          <span className="text-xs">Profile</span>
        </Link>
      </nav>
    </div>
  );
};

export default UserDashboard;
