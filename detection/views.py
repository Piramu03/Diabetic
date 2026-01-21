from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.conf import settings
import base64
import re
import os
from .forms import RetinopathyTestForm
from .models import RetinopathyTest, DietaryRecommendation, Country
from django.views.decorators.csrf import ensure_csrf_cookie
from django.db.models import Q

# ✅ Import your actual detector from detection/detector.py
from . import detector


def home(request):
    return render(request, 'home.html')


@ensure_csrf_cookie
def detect_retinopathy(request):
    """
    Handles retina image upload or camera capture for Diabetic Retinopathy detection.
    Integrates with TensorFlow/Keras model (cnn_model_ALL.keras).
    """
    if request.method == 'POST':
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

        try:
            # --- Case 1: Upload Image (AJAX form) ---
            if is_ajax and request.FILES.get('image'):
                form = RetinopathyTestForm(request.POST, request.FILES)
                if form.is_valid():
                    country = form.cleaned_data['country']
                    image_file = request.FILES['image']

                    # 🧠 Run model prediction
                    result, confidence = detector.predict(image_file)
                    stage_info = get_dr_stage_info(result)
                    print("🔍 [AJAX Upload] Stage =", stage_info['key'], "| Model Output =", result)

                    # 📝 Save test result
                    test = RetinopathyTest.objects.create(
                        image=image_file,
                        result=stage_info['key'],
                        confidence=confidence
                    )

                    return JsonResponse({
                        'success': True,
                        'result': stage_info['display_name'],
                        'stage_description': stage_info['description'],
                        'stage_number': stage_info['number'],
                        'stage_key': stage_info['key'],
                        'test_id': test.id,
                        'country_id': country.id
                    })

                return JsonResponse({'success': False, 'message': 'Invalid form data.'}, status=400)

            # --- Case 2: Camera (Base64 Image) ---
            elif is_ajax and request.POST.get('image_data'):
                image_data = request.POST['image_data']
                country_id = request.POST.get('country')

                if not country_id:
                    return JsonResponse({'success': False, 'message': 'Country selection required.'}, status=400)

                try:
                    country = Country.objects.get(id=country_id)
                except Country.DoesNotExist:
                    return JsonResponse({'success': False, 'message': 'Invalid country selected.'}, status=400)

                # Decode base64 image
                image_data = re.sub(r'^data:image/.+;base64,', '', image_data)
                image_data = base64.b64decode(image_data)

                # 🧠 Save temporarily for prediction
                temp_path = os.path.join(settings.MEDIA_ROOT, 'temp_capture.png')
                with open(temp_path, 'wb') as f:
                    f.write(image_data)

                result, confidence = detector.predict(temp_path)
                stage_info = get_dr_stage_info(result)
                print("🔍 [Camera Input] Stage =", stage_info['key'], "| Model Output =", result)

                # Cleanup
                if os.path.exists(temp_path):
                    os.remove(temp_path)

                test = RetinopathyTest.objects.create(
                    result=stage_info['key'],
                    confidence=confidence
                )

                return JsonResponse({
                    'success': True,
                    'result': stage_info['display_name'],
                    'stage_description': stage_info['description'],
                    'stage_number': stage_info['number'],
                    'stage_key': stage_info['key'],
                    'test_id': test.id,
                    'country_id': country.id
                })

            # --- Case 3: Normal POST (Non-AJAX) ---
            else:
                form = RetinopathyTestForm(request.POST, request.FILES)
                if form.is_valid():
                    country = form.cleaned_data['country']
                    image_file = request.FILES['image']

                    result, confidence = detector.predict(image_file)
                    stage_info = get_dr_stage_info(result)
                    print("🔍 [Normal POST] Stage =", stage_info['key'], "| Model Output =", result)

                    test = RetinopathyTest.objects.create(
                        image=image_file,
                        result=stage_info['key'],
                        confidence=confidence
                    )

                    # Get matching dietary recommendation
                    diet_recommendation = DietaryRecommendation.objects.filter(
                        condition=stage_info['key'], country=country
                    ).first() or DietaryRecommendation.objects.filter(
                        condition=stage_info['key'], is_default=True
                    ).first()

                    return render(request, 'detection_result.html', {
                        'test': test,
                        'diet_recommendation': diet_recommendation,
                        'selected_country': country,
                        'stage_info': stage_info
                    })

                return render(request, 'detect_retinopathy.html', {'form': form})

        except Exception as e:
            print(f"[❌ ERROR in detect_retinopathy] {e}")
            if is_ajax:
                return JsonResponse({'success': False, 'message': f'Server error: {e}'}, status=500)
            return render(request, 'detect_retinopathy.html', {'form': RetinopathyTestForm(), 'error_message': str(e)})

    # ✅ GET request
    return render(request, 'detect_retinopathy.html', {'form': RetinopathyTestForm()})


# ==========================================================
# 🎯 Helper Functions
# ==========================================================

def get_dr_stage_info(result):
    """
    Maps AI model's output label to human-friendly stage details.
    """
    cleaned_result = result.strip().lower()
    stages = {
        'no_dr': {
            'number': 'Stage 0',
            'display_name': 'No Diabetic Retinopathy',
            'description': 'Healthy retina. Continue diabetic care to prevent progression.',
            'key': 'no_dr'
        },
        'mild': {
            'number': 'Stage 1',
            'display_name': 'Mild Diabetic Retinopathy',
            'description': 'Early microaneurysms detected. Maintain sugar and blood pressure levels.',
            'key': 'mild'
        },
        'moderate': {
            'number': 'Stage 2',
            'display_name': 'Moderate Diabetic Retinopathy',
            'description': 'Some blood vessel blockage detected. Regular eye monitoring required.',
            'key': 'moderate'
        },
        'severe': {
            'number': 'Stage 3',
            'display_name': 'Severe Diabetic Retinopathy',
            'description': 'Multiple vessel blockages and hemorrhages present. Seek specialist care.',
            'key': 'severe'
        },
        'proliferative': {
            'number': 'Stage 4',
            'display_name': 'Proliferative Diabetic Retinopathy',
            'description': 'Abnormal new blood vessel growth detected. Immediate medical attention required.',
            'key': 'proliferative'
        }
    }

    for key, stage in stages.items():
        if key in cleaned_result:
            return stage

    # Default fallback
    return {
        'number': 'Unknown',
        'display_name': result.title(),
        'description': 'Consult an ophthalmologist for further evaluation.',
        'key': cleaned_result.replace(' ', '_')
    }


# ==========================================================
# 🩺 Diet & Utility Views
# ==========================================================

def dietary_recommendations(request):
    stage = request.GET.get("stage")
    country_id = request.GET.get("country")

    diet_recommendation = None
    condition_name = None

    if stage:
        stage_key = stage.strip().lower()
        filters = Q(condition__iexact=stage_key) | Q(condition__icontains=stage_key)

        if country_id:
            diet_recommendation = DietaryRecommendation.objects.filter(
                filters & (Q(country_id=country_id) | Q(country__isnull=True))
            ).first()
        else:
            diet_recommendation = DietaryRecommendation.objects.filter(
                filters & Q(country__isnull=True)
            ).first()

        condition_map = {
            "no_dr": "No Diabetic Retinopathy",
            "mild": "Mild Diabetic Retinopathy",
            "moderate": "Moderate Diabetic Retinopathy",
            "severe": "Severe Diabetic Retinopathy",
            "proliferative": "Proliferative Diabetic Retinopathy"
        }
        condition_name = condition_map.get(stage_key, stage.title())

    return render(request, "dietary_recommendations.html", {
        "diet_recommendation": diet_recommendation,
        "condition_name": condition_name
    })


def test_history(request):
    tests = RetinopathyTest.objects.all().order_by('-created_at')[:10]
    return render(request, 'test_history.html', {'tests': tests})


def delete_test(request, test_id):
    try:
        test = RetinopathyTest.objects.get(id=test_id)
        if test.image and os.path.isfile(test.image.path):
            os.remove(test.image.path)
        test.delete()
    except RetinopathyTest.DoesNotExist:
        pass
    return redirect('test_history')


def detection_result(request, test_id):
    try:
        test = RetinopathyTest.objects.get(id=test_id)
        diet_recommendation = DietaryRecommendation.objects.filter(condition=test.result).first()
        return render(request, 'detection_result.html', {
            'test': test,
            'diet_recommendation': diet_recommendation
        })
    except RetinopathyTest.DoesNotExist:
        return redirect('detect_retinopathy')


def about(request):
    return render(request, 'about.html')


def contact(request):
    return render(request, 'contact.html')


def change_language(request):
    if request.method == 'POST':
        language = request.POST.get('language')
        if language in [lang[0] for lang in settings.LANGUAGES]:
            request.session['django_language'] = language
    return redirect(request.META.get('HTTP_REFERER', 'home'))

def test_detail(request, test_id):
    try:
        test = RetinopathyTest.objects.get(id=test_id)
        diet_recommendation = DietaryRecommendation.objects.filter(condition=test.result).first()
        return render(request, 'test_detail.html', {
            'test': test,
            'diet_recommendation': diet_recommendation
        })
    except RetinopathyTest.DoesNotExist:
        return redirect('test_history')
