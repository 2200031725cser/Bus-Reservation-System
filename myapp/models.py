from django.db import models


# =====================
# Bus Model
# =====================
class Bus(models.Model):
    bus_name = models.CharField(max_length=30)
    source = models.CharField(max_length=30)
    dest = models.CharField(max_length=30)
    nos = models.DecimalField(decimal_places=0, max_digits=2)   # No. of seats
    rem = models.DecimalField(decimal_places=0, max_digits=2)   # Remaining seats
    price = models.DecimalField(decimal_places=2, max_digits=6)
    date = models.DateField()
    time = models.TimeField()
    
    class Meta:
        verbose_name_plural = "List of Buses"

    def __str__(self):
        return self.bus_name


# =====================
# User Model
# =====================
class User(models.Model):
    user_id = models.AutoField(primary_key=True)
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=30)
    password = models.CharField(max_length=30)   # ⚠️ Better to hash later
    
    class Meta:
        verbose_name_plural = "List of Users"

    def __str__(self):
        return self.email
    


# =====================
# Bookings with Payment Info
# =====================
class Book(models.Model):
    BOOKED = 'B'
    CANCELLED = 'C'

    TICKET_STATUSES = (
        (BOOKED, 'Booked'),
        (CANCELLED, 'Cancelled'),
    )

    # Booking details
    email = models.EmailField()
    name = models.CharField(max_length=30)
    userid = models.DecimalField(decimal_places=0, max_digits=2)
    busid = models.DecimalField(decimal_places=0, max_digits=2)
    bus_name = models.CharField(max_length=30)
    source = models.CharField(max_length=30)
    dest = models.CharField(max_length=30)
    nos = models.DecimalField(decimal_places=0, max_digits=2)
    price = models.DecimalField(decimal_places=2, max_digits=6)
    date = models.DateField()
    time = models.TimeField()
    status = models.CharField(choices=TICKET_STATUSES, default=BOOKED, max_length=2)

    # Payment details
    order_id = models.CharField(max_length=100, blank=True, null=True)     # Razorpay Order ID
    payment_id = models.CharField(max_length=100, blank=True, null=True)   # Razorpay Payment ID
    amount = models.FloatField(default=0.0)                                # Amount paid
    paid = models.BooleanField(default=False)                              # Payment status
    
    class Meta:
        verbose_name_plural = "List of Bookings"

    def __str__(self):
        return f"{self.email} | {self.bus_name} | {'Paid' if self.paid else 'Pending'}"
