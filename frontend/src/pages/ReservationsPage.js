import React, { useState, useEffect } from 'react';
import { useNavigate, Link, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { reservationsAPI } from '../services/api';
import { Button } from '../components/ui/button';
import { Card, CardContent } from '../components/ui/card';
import { Badge } from '../components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../components/ui/dialog';
import { toast } from 'sonner';
import { 
  ArrowLeft, Calendar, Clock, Building2, Car, X,
  Home, Plus, User, MapPin, CheckCircle2, QrCode
} from 'lucide-react';
import { format } from 'date-fns';

const ReservationsPage = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [reservations, setReservations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [qrDialogOpen, setQrDialogOpen] = useState(false);
  const [qrData, setQrData] = useState(null);
  const [qrLoading, setQrLoading] = useState(false);
  const [selectedRes, setSelectedRes] = useState(null);

  useEffect(() => {
    fetchReservations();
  }, []);

  const fetchReservations = async () => {
    try {
      const response = await reservationsAPI.getAll({});
      setReservations(response.data);
    } catch (error) {
      toast.error('Failed to load reservations');
    } finally {
      setLoading(false);
    }
  };

  const handleCancelReservation = async (reservationId) => {
    if (!window.confirm('Are you sure you want to cancel this reservation?')) return;
    
    try {
      await reservationsAPI.cancel(reservationId);
      toast.success('Reservation cancelled');
      fetchReservations();
    } catch (error) {
      toast.error('Failed to cancel reservation');
    }
  };

  const handleViewQR = async (reservation) => {
    setSelectedRes(reservation);
    setQrDialogOpen(true);
    
    // Check if QR is already in the reservation data
    if (reservation.qr_code) {
      setQrData(reservation.qr_code);
      return;
    }
    
    setQrLoading(true);
    try {
      const response = await reservationsAPI.getQRCode(reservation.id);
      setQrData(response.data.qr_code);
    } catch (error) {
      toast.error('Failed to load QR code');
    } finally {
      setQrLoading(false);
    }
  };

  const activeReservations = reservations.filter(r => 
    r.status === 'pending' || r.status === 'confirmed'
  );
  const pastReservations = reservations.filter(r => 
    r.status === 'completed' || r.status === 'cancelled' || r.status === 'no_show'
  );

  const getStatusConfig = (status) => {
    switch (status) {
      case 'confirmed':
        return { color: 'bg-green-100 text-green-800', icon: CheckCircle2 };
      case 'pending':
        return { color: 'bg-yellow-100 text-yellow-800', icon: Clock };
      case 'cancelled':
        return { color: 'bg-red-100 text-red-800', icon: X };
      case 'no_show':
        return { color: 'bg-red-100 text-red-800', icon: X };
      default:
        return { color: 'bg-gray-100 text-gray-800', icon: Clock };
    }
  };

  const ReservationCard = ({ reservation }) => {
    const statusConfig = getStatusConfig(reservation.status);
    const StatusIcon = statusConfig.icon;
    const canCancel = reservation.status === 'pending' || reservation.status === 'confirmed';
    const canShowQR = reservation.status === 'pending' || reservation.status === 'confirmed';
    
    return (
      <Card className="overflow-hidden" data-testid={`reservation-card-${reservation.id}`}>
        <CardContent className="p-0">
          <div className="flex">
            {/* Status Bar */}
            <div className={`w-1.5 ${reservation.status === 'confirmed' ? 'bg-green-500' : reservation.status === 'pending' ? 'bg-yellow-500' : 'bg-red-500'}`}></div>
            
            <div className="flex-1 p-4">
              <div className="flex items-start justify-between mb-3">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <Badge className={statusConfig.color}>
                      <StatusIcon className="w-3 h-3 mr-1" />
                      {reservation.status}
                    </Badge>
                    <span className="text-xs text-gray-500">{reservation.booking_type}</span>
                  </div>
                  <h3 className="font-semibold text-gray-800">{reservation.building_name}</h3>
                </div>
                {canShowQR && (
                  <Button
                    variant="outline"
                    size="sm"
                    className="border-[#1a2b4a] text-[#1a2b4a] hover:bg-[#1a2b4a] hover:text-white"
                    onClick={() => handleViewQR(reservation)}
                    data-testid={`qr-btn-${reservation.id}`}
                  >
                    <QrCode className="w-4 h-4 mr-1" />
                    QR
                  </Button>
                )}
              </div>
              
              <div className="space-y-2 text-sm">
                <div className="flex items-center gap-2 text-gray-600">
                  <MapPin className="w-4 h-4 text-[#1a2b4a]" />
                  <span>{reservation.floor_label} - Slot <span className="font-mono font-bold">{reservation.slot_label}</span></span>
                </div>
                
                <div className="flex items-center gap-2 text-gray-600">
                  <Calendar className="w-4 h-4 text-[#1a2b4a]" />
                  <span>{format(new Date(reservation.date), 'EEEE, MMMM dd, yyyy')}</span>
                </div>
                
                <div className="flex items-center gap-2 text-gray-600">
                  <Clock className="w-4 h-4 text-[#1a2b4a]" />
                  <span>{reservation.start_time} - {reservation.end_time}</span>
                </div>
                
                <div className="flex items-center gap-2 text-gray-600">
                  <Car className="w-4 h-4 text-[#1a2b4a]" />
                  <span className="font-mono">{reservation.vehicle_plate}</span>
                </div>
              </div>
              
              {canCancel && (
                <div className="mt-4 pt-3 border-t border-gray-100">
                  <Button
                    variant="outline"
                    size="sm"
                    className="w-full text-red-600 border-red-200 hover:bg-red-50 hover:text-red-700 hover:border-red-300"
                    onClick={() => handleCancelReservation(reservation.id)}
                    data-testid={`cancel-btn-${reservation.id}`}
                  >
                    <X className="w-4 h-4 mr-2" />
                    Cancel Booking
                  </Button>
                </div>
              )}
            </div>
          </div>
        </CardContent>
      </Card>
    );
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-[#1a2b4a]"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 pb-20 md:pb-8" data-testid="reservations-page">
      {/* Header */}
      <header className="bg-[#1a2b4a] text-white px-4 py-3 md:px-8">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button 
              variant="ghost" 
              className="text-white hover:bg-white/20 p-2"
              onClick={() => navigate('/dashboard')}
            >
              <ArrowLeft className="w-5 h-5" />
            </Button>
            <img 
              src="/cl-logo.png" 
              alt="Cebuana Lhuillier" 
              className="h-8 w-auto"
            />
            <div className="hidden md:block">
              <p className="text-xs text-white/70">My Reservations ({reservations.length})</p>
            </div>
          </div>
          
          <Button 
            className="bg-[#d63031] text-white hover:bg-[#c0392b] rounded-full"
            onClick={() => navigate('/book')}
            data-testid="new-booking-btn"
          >
            <Plus className="w-4 h-4 mr-2" />
            New Booking
          </Button>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-6xl mx-auto px-4 py-6 md:px-8">
        <Tabs defaultValue="active" className="w-full">
          <TabsList className="grid w-full grid-cols-2 mb-6">
            <TabsTrigger value="active" data-testid="active-tab">
              Active ({activeReservations.length})
            </TabsTrigger>
            <TabsTrigger value="past" data-testid="past-tab">
              History ({pastReservations.length})
            </TabsTrigger>
          </TabsList>
          
          <TabsContent value="active">
            {activeReservations.length === 0 ? (
              <Card className="border-dashed border-2 border-gray-200">
                <CardContent className="p-12 text-center">
                  <Calendar className="w-16 h-16 mx-auto text-gray-300 mb-4" />
                  <h3 className="text-lg font-semibold text-gray-600 mb-2">No Active Reservations</h3>
                  <p className="text-gray-500 mb-4">Book a parking spot to get started</p>
                  <Button 
                    className="bg-[#1a2b4a] hover:bg-[#0f1c33] text-white rounded-full"
                    onClick={() => navigate('/book')}
                  >
                    <Plus className="w-4 h-4 mr-2" />
                    Book Now
                  </Button>
                </CardContent>
              </Card>
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {activeReservations.map((reservation) => (
                  <ReservationCard key={reservation.id} reservation={reservation} />
                ))}
              </div>
            )}
          </TabsContent>
          
          <TabsContent value="past">
            {pastReservations.length === 0 ? (
              <Card className="border-dashed border-2 border-gray-200">
                <CardContent className="p-12 text-center">
                  <Clock className="w-16 h-16 mx-auto text-gray-300 mb-4" />
                  <h3 className="text-lg font-semibold text-gray-600 mb-2">No Past Reservations</h3>
                  <p className="text-gray-500">Your completed and cancelled bookings will appear here</p>
                </CardContent>
              </Card>
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {pastReservations.map((reservation) => (
                  <ReservationCard key={reservation.id} reservation={reservation} />
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </main>

      {/* QR Code Dialog */}
      <Dialog open={qrDialogOpen} onOpenChange={setQrDialogOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle className="text-center">Parking QR Code</DialogTitle>
          </DialogHeader>
          {selectedRes && (
            <div className="space-y-4" data-testid="qr-dialog">
              <div className="bg-white rounded-xl p-4 flex items-center justify-center">
                {qrLoading ? (
                  <div className="w-48 h-48 flex items-center justify-center">
                    <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-b-2 border-[#1a2b4a]"></div>
                  </div>
                ) : qrData ? (
                  <img 
                    src={qrData} 
                    alt="QR Code" 
                    className="w-48 h-48" 
                    data-testid="qr-code-image"
                  />
                ) : (
                  <div className="w-48 h-48 flex items-center justify-center text-gray-400">
                    <QrCode className="w-16 h-16" />
                  </div>
                )}
              </div>
              <div className="bg-gray-50 rounded-lg p-3 space-y-1 text-sm text-center">
                <p className="font-semibold text-[#1a2b4a]">{selectedRes.building_name}</p>
                <p className="text-gray-600">{selectedRes.floor_label} - Slot {selectedRes.slot_label}</p>
                <p className="text-gray-600">{format(new Date(selectedRes.date), 'MMM dd, yyyy')}</p>
                <p className="text-gray-600">{selectedRes.start_time} - {selectedRes.end_time}</p>
                <p className="font-mono font-bold text-[#1a2b4a]">{selectedRes.vehicle_plate}</p>
              </div>
              <p className="text-xs text-center text-gray-400">Show this QR code to the parking attendant</p>
            </div>
          )}
        </DialogContent>
      </Dialog>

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

export default ReservationsPage;
