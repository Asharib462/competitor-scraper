# Product Matching Tool - Frontend

Simple, fast web interface for finding Danfoss equivalents to competitor products.

## 🚀 Quick Start

### 1. Make sure the API is running

```bash
# From project root
python3 -m uvicorn api.main:app --reload

# Or use the startup script
./start_api.sh
```

The API should be running at `http://localhost:8000`

### 2. Open the frontend

Simply open `index.html` in your web browser:

```bash
# macOS
open index.html

# Linux
xdg-open index.html

# Windows
start index.html

# Or just double-click index.html
```

That's it! No build process, no npm install, no dependencies.

---

## 🎨 Features

### Search Interface
- **Manufacturer selection** - Choose from Sporlan, Parker, Sanhua, or Alco
- **Smart autocomplete** - Real-time suggestions as you type
- **Fast search** - Results in <100ms using pre-computed matches

### Results Display
- **Match scoring** - See 0-100% compatibility scores
- **Match types** - Exact, Equivalent, Similar, or Alternative
- **Key specs** - Visual comparison of critical specifications
- **Notable differences** - Highlighted incompatibilities
- **Compatible coils** - See valve-coil pairings (when available)

### User Experience
- **Loading states** - Clear feedback during searches
- **Empty states** - Helpful messages when no matches found
- **Error handling** - Graceful degradation if API is unavailable
- **Product details** - Full specifications in a modal popup
- **Responsive design** - Works on desktop, tablet, and mobile

---

## 📁 Files

```
frontend/
├── index.html      # Main HTML structure
├── styles.css      # Complete styling (professional blue/gray theme)
├── app.js          # All JavaScript logic (API calls, UI updates)
└── README.md       # This file
```

**Total size:** ~25KB (no framework overhead!)

---

## 🔌 API Integration

The frontend connects to the FastAPI backend at `http://localhost:8000`.

**Endpoints used:**
1. `GET /api/v1/products/autocomplete` - Model number suggestions
2. `GET /api/v1/products/search` - Find Danfoss equivalents
3. `GET /api/v1/products/{id}` - Product details

To change the API URL, edit `app.js`:

```javascript
const API_BASE_URL = 'http://localhost:8000';  // Change this if needed
```

---

## 🎯 Usage Example

### Search Flow

1. **Select manufacturer** (e.g., "Sporlan Division")
2. **Type model number** (e.g., "B6")
   - Autocomplete shows: B6, B6F1, B6P1, B6S1...
3. **Select from autocomplete** or continue typing
4. **Click "Find Danfoss Equivalents"**
5. **View results** - See matching Danfoss products with scores
6. **Click "View Full Specifications"** for detailed specs

### Example Results

Searching for **Sporlan B6F1** returns:

- **EVO 201** - 75% match (Similar)
- **CSV 6** - 75% match (Similar)
- **EVO 202** - 75% match (Similar)
- **EVR 1.5** - 75% match (Similar)
- **EVG 3** - 75% match (Similar)

Each result shows:
- Match score and type
- Key specifications (connection, pressure, temperature, voltage, flow)
- Notable differences (orifice size, temperature range, etc.)

---

## 🎨 Design Principles

Following the UI/UX design document (see `docs/UI_UX_DESIGN.md`):

1. **INPUT = Competitor product** → **OUTPUT = Danfoss codes**
2. **Simplicity first** - No authentication, no cart, no quotes (MVP scope)
3. **Professional appearance** - Clean blue/gray palette
4. **Fast and responsive** - Instant autocomplete, <100ms searches
5. **Clear feedback** - Loading states, errors, empty states

---

## 🛠️ Customization

### Change Colors

Edit `styles.css` root variables:

```css
:root {
    --primary-color: #0066CC;      /* Main blue */
    --primary-hover: #0052A3;      /* Darker blue */
    --success-color: #28A745;      /* Green */
    --warning-color: #FFC107;      /* Yellow */
    --danger-color: #DC3545;       /* Red */
    /* ... */
}
```

### Add Manufacturers

Edit `index.html` manufacturer dropdown:

```html
<select id="manufacturer" name="manufacturer" required>
    <option value="">Select manufacturer...</option>
    <option value="sporlan">Sporlan Division</option>
    <option value="parker">Parker Hannifin</option>
    <option value="sanhua">Sanhua Europe</option>
    <option value="alco">Copeland Alco Controls</option>
    <!-- Add more here -->
</select>
```

### Change Result Limit

Edit `app.js` search function:

```javascript
// Change limit=20 to whatever you want (max 50)
const url = `${API_BASE_URL}/api/v1/products/search?model_number=${encodeURIComponent(modelNumber)}&manufacturer=${encodeURIComponent(manufacturer)}&limit=20`;
```

---

## 🐛 Troubleshooting

### "Failed to search for products. Please check the API is running."

**Problem:** Frontend can't connect to backend API

**Solutions:**
1. Check API is running: `curl http://localhost:8000/`
2. Start the API: `python3 -m uvicorn api.main:app --reload`
3. Check browser console for CORS errors
4. Verify API_BASE_URL in `app.js` matches your API address

### Autocomplete not working

**Problem:** Dropdown doesn't appear when typing

**Solutions:**
1. Select a manufacturer first (optional but helps narrow results)
2. Type at least 1 character
3. Wait 300ms for debounce
4. Check browser console for errors
5. Verify `/api/v1/products/autocomplete` endpoint works:
   ```bash
   curl "http://localhost:8000/api/v1/products/autocomplete?q=B6"
   ```

### No results found

**Problem:** Search returns empty state

**Solutions:**
1. Verify the product exists in database:
   ```bash
   curl "http://localhost:8000/api/v1/products/autocomplete?q=YourModel"
   ```
2. Check manufacturer name matches exactly
3. Verify matches have been computed:
   ```bash
   python3 database/compute_matches.py
   ```

### CORS errors in browser console

**Problem:** Browser blocks API requests

**Solution:** Ensure API has CORS enabled (already configured in `api/main.py`)

---

## 📊 Performance

- **Page load:** <1 second
- **Autocomplete delay:** 300ms debounce
- **Search time:** <100ms (pre-computed matches)
- **Modal load:** <50ms
- **Total size:** ~25KB (HTML + CSS + JS)

No webpack, no bundler, no build step = instant development!

---

## 🚢 Deployment

### Static Hosting (Recommended)

Since this is pure HTML/CSS/JS, deploy to any static host:

**Netlify / Vercel / GitHub Pages:**
1. Update `API_BASE_URL` in `app.js` to your production API
2. Upload `frontend/` folder
3. Done!

**Nginx:**
```nginx
server {
    listen 80;
    server_name your-domain.com;
    root /path/to/frontend;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

**Apache:**
```apache
<VirtualHost *:80>
    ServerName your-domain.com
    DocumentRoot /path/to/frontend

    <Directory /path/to/frontend>
        Options Indexes FollowSymLinks
        AllowOverride All
        Require all granted
    </Directory>
</VirtualHost>
```

### Important: Update API URL for Production

Before deploying, change the API URL in `app.js`:

```javascript
// Development
const API_BASE_URL = 'http://localhost:8000';

// Production
const API_BASE_URL = 'https://api.yourdomain.com';
```

---

## ✅ Status

**Current:** Fully functional MVP

- ✅ Search interface
- ✅ Autocomplete
- ✅ Results display with match scores
- ✅ Key specs comparison
- ✅ Notable differences
- ✅ Product details modal
- ✅ Loading states
- ✅ Empty states
- ✅ Error handling
- ✅ Responsive design

**Ready for production use!**

---

## 📚 Related Documentation

- [API Documentation](../README_API.md) - Backend endpoints
- [UI/UX Design](../docs/UI_UX_DESIGN.md) - Design specifications
- [Database Guide](../README_DATABASE.md) - Database structure
