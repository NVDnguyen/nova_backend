class Product:
    def __init__(self, data):
        """
        Khởi tạo Product từ dictionary
        """
        self._id = data.get("id")
        self._name = data.get("name")
        self._subtitle = data.get("subtitle")
        self._price = data.get("price")
        self._currency = data.get("currency")
        self._quantity = data.get("quantity")
        self._unit = data.get("unit")
        self._product_img_url = data.get("product_img_url")
        self._barcode = data.get("barcode")

    # --- Getter methods ---
    def get_id(self):
        return self._id

    def get_name(self):
        return self._name

    def get_subtitle(self):
        return self._subtitle

    def get_price(self):
        return self._price

    def get_currency(self):
        return self._currency

    def get_quantity(self):
        return self._quantity

    def get_unit(self):
        return self._unit

    def get_product_img_url(self):
        return self._product_img_url

    def get_barcode(self):
        return self._barcode

    # Tùy chọn: hiển thị thông tin sản phẩm
    def __str__(self):
        return f"{self._name} ({self._barcode}) - {self._price} {self._currency}"
